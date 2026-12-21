"""
FindNest Search & Discovery Endpoints.
"""

import logging
import math
from fastapi import APIRouter, Depends, File, Query, UploadFile
import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_optional_user
from app.models.report import Report, ReportStatus
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.report import ReportResponse
from app.services.report_service import ReportService
from app.services.storage_service import StorageService
from app.services.visual_embedding_service import VisualEmbeddingService

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/text", response_model=PaginatedResponse[ReportResponse])
async def search_reports(
    q: str = Query(..., min_length=2),
    state: str | None = None,
    district: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """Keyword & semantic search across Telangana and Andhra Pradesh."""
    service = ReportService(db)
    items, total = await service.search_reports(
        q=q,
        state=state,
        district=district,
        page=page,
        page_size=page_size,
    )
    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_prev": page > 1,
    }


@router.post("/visual", response_model=PaginatedResponse[ReportResponse])
async def search_by_image(
    file: UploadFile = File(...),
    state: str | None = None,
    district: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """AI Visual search using MobileCLIP-S0 ONNX embeddings against active reports."""
    content = await StorageService.read_upload_bytes_limited(file)
    clean_img, _, _ = StorageService.validate_and_sanitize_image(
        content, file.filename or "query.jpg"
    )
    query_emb = await VisualEmbeddingService.extract_visual_features_async(clean_img)

    if query_emb is None:
        logger.warning("Visual search skipped because visual embedding inference is unavailable.")
        return {
            "items": [],
            "total": 0,
            "page": page,
            "page_size": page_size,
            "total_pages": 0,
            "has_next": False,
            "has_prev": False,
        }

    # Fetch only active/submitted reports that have photographs
    stmt = (
        select(Report)
        .options(selectinload(Report.photographs))
        .where(Report.status.in_([ReportStatus.ACTIVE, ReportStatus.SUBMITTED]))
        .where(Report.photographs.any())
    )
    if state:
        stmt = stmt.where(Report.state == state)
    if district:
        stmt = stmt.where(Report.district == district)

    res = await db.execute(stmt)
    candidate_reports = list(res.scalars().all())

    min_similarity = settings.VISUAL_SEARCH_MIN_SIMILARITY
    remaining_compute = settings.VISUAL_LAZY_MIGRATION_LIMIT_PER_REQUEST
    scored_reports: list[tuple[float, Report]] = []

    for r in candidate_reports:
        if not r.photographs:
            continue

        best_sim = 0.0
        has_compatible_emb = False
        for p in r.photographs:
            p_emb = await VisualEmbeddingService.get_or_create_photo_embedding(
                db, p, allow_compute=False
            )
            if p_emb is None and remaining_compute > 0:
                p_emb = await VisualEmbeddingService.get_or_create_photo_embedding(
                    db, p, allow_compute=True
                )
                remaining_compute -= 1

            if p_emb is not None:
                has_compatible_emb = True
                raw_sim = float(np.dot(query_emb, p_emb))
                calibrated = VisualEmbeddingService.calibrate_similarity(raw_sim)
                if calibrated > best_sim:
                    best_sim = calibrated

        if has_compatible_emb and best_sim >= min_similarity:
            scored_reports.append((best_sim, r))

    try:
        await db.commit()
    except Exception as exc:
        logger.warning("Failed to commit lazily generated visual search embeddings: %s", exc)
        await db.rollback()

    scored_reports.sort(key=lambda x: x[0], reverse=True)
    total = len(scored_reports)

    start = (page - 1) * page_size
    end = start + page_size

    # Serialize detached response models cleanly without mutating persistent ORM relationships
    items = [
        ReportResponse.model_validate(r).model_copy(
            update={
                "private_details": None,
                "similarity_score": round(score, 4),
            }
        )
        for score, r in scored_reports[start:end]
    ]

    total_pages = math.ceil(total / page_size) if total > 0 else 0
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_prev": page > 1,
    }
