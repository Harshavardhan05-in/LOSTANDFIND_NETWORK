"""
FindNest Search & Discovery Endpoints.
"""

import math
from fastapi import APIRouter, Depends, File, Query, UploadFile
import numpy as np
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.deps import get_optional_user
from app.models.report import Report, ReportStatus
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.report import ReportResponse
from app.services.report_service import ReportService
from app.services.storage_service import StorageService
from app.services.visual_embedding_service import VisualEmbeddingService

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
    """AI Visual search using uploaded photograph compared against active reports."""
    content = await file.read()
    clean_img, _, _ = StorageService.validate_and_sanitize_image(
        content, file.filename or "query.jpg"
    )
    query_emb = VisualEmbeddingService.extract_visual_features(clean_img)

    # Fetch active reports with photographs
    stmt = (
        select(Report)
        .options(
            selectinload(Report.photographs),
            selectinload(Report.private_details),
        )
        .where(Report.status.in_([ReportStatus.ACTIVE, ReportStatus.SUBMITTED]))
    )
    if state:
        stmt = stmt.where(Report.state == state)
    if district:
        stmt = stmt.where(Report.district == district)

    res = await db.execute(stmt)
    all_reports = list(res.scalars().all())

    # Score reports based on maximum similarity with their photographs
    scored_reports = []
    for r in all_reports:
        # Strip private clues for public search
        r.private_details = None
        if not r.photographs:
            continue

        best_sim = 0.0
        for p in r.photographs:
            p_emb = await VisualEmbeddingService.get_or_create_photo_embedding(db, p)
            if p_emb is not None:
                sim = float(np.dot(query_emb, p_emb))
                if sim > best_sim:
                    best_sim = sim

        scored_reports.append((best_sim, r))

    # Sort descending by visual similarity
    scored_reports.sort(key=lambda x: x[0], reverse=True)
    total = len(scored_reports)

    start = (page - 1) * page_size
    end = start + page_size
    items = [r for _, r in scored_reports[start:end]]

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
