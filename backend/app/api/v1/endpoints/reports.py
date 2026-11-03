"""
FindNest Lost & Found Report Endpoints.
"""

import math
import uuid
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user, get_optional_user
from app.models.report import ReportStatus, ReportType
from app.models.user import User
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.report import ReportCreate, ReportResponse, ReportUpdate
from app.services.report_service import ReportService

router = APIRouter()


@router.post("", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
@router.post("/", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
async def create_report(
    payload: ReportCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Submit a new Lost or Found item report."""
    service = ReportService(db)
    report = await service.create_report(current_user.id, payload)
    return report


@router.get("", response_model=PaginatedResponse[ReportResponse])
@router.get("/", response_model=PaginatedResponse[ReportResponse])
async def list_reports(
    type: ReportType | None = None,
    status: ReportStatus | None = None,
    category_id: uuid.UUID | None = None,
    state: str | None = None,
    district: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Discover active public reports with state/district filters."""
    service = ReportService(db)
    items, total = await service.list_reports(
        report_type=type,
        status=status,
        category_id=category_id,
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


@router.get("/my", response_model=PaginatedResponse[ReportResponse])
@router.get("/my-reports", response_model=PaginatedResponse[ReportResponse])
async def list_my_reports(
    current_user: User = Depends(get_current_user),
    page: int = Query(1, ge=1),
    page_size: int | None = Query(None, ge=1, le=100),
    limit: int | None = Query(None, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve all reports submitted by the authenticated user."""
    size = limit or page_size or 20
    service = ReportService(db)
    items, total = await service.list_reports(
        user_id=current_user.id,
        page=page,
        page_size=size,
    )
    total_pages = math.ceil(total / size) if total > 0 else 0
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": size,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_prev": page > 1,
    }


@router.get("/{report_id}", response_model=ReportResponse)
async def get_report_detail(
    report_id: uuid.UUID,
    current_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """Get report details (private verification clues filtered by permission)."""
    service = ReportService(db)
    return await service.get_report_by_id(report_id, current_user=current_user)


@router.patch("/{report_id}", response_model=ReportResponse)
async def update_report(
    report_id: uuid.UUID,
    payload: ReportUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update report details if not under active dispute/recovery."""
    service = ReportService(db)
    return await service.update_report(report_id, current_user, payload)


@router.delete("/{report_id}", response_model=MessageResponse)
async def cancel_report(
    report_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Cancel or close report."""
    service = ReportService(db)
    await service.cancel_report(report_id, current_user)
    return {"message": "Report cancelled successfully", "success": True}
