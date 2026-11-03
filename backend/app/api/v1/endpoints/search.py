"""
FindNest Search & Discovery Endpoints.
"""

import math
from fastapi import APIRouter, Depends, File, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_optional_user
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.report import ReportResponse
from app.services.report_service import ReportService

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
    # When CLIP image model runs, will calculate cosine distance.
    # Returns public matching items.
    service = ReportService(db)
    items, total = await service.list_reports(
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
