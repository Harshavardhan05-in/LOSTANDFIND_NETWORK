"""
FindNest Lost & Found Report Endpoints.
"""

import math
from pathlib import Path
import uuid
from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user, get_optional_user
from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.models.report import ReportPhotograph, ReportStatus, ReportType
from app.models.user import User, UserRole
from app.schemas.claim import (
    VerificationQuestionCreate,
    VerificationQuestionResponse,
    VerificationQuestionUpdate,
)
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.report import ReportContactResponse, ReportCreate, ReportResponse, ReportUpdate
from app.services.report_service import ReportService
from app.services.storage_service import StorageService
from app.services.verification_question_service import VerificationQuestionService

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
    search: str | None = None,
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
        search=search,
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


@router.get("/{report_id}/contact", response_model=ReportContactResponse)
async def get_report_contact(
    report_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve private reporter contact number strictly for the report owner or authorized staff."""
    service = ReportService(db)
    return await service.get_report_contact(report_id, current_user)


@router.get(
    "/{report_id}/verification-questions",
    response_model=list[VerificationQuestionResponse],
)
async def list_report_verification_questions(
    report_id: uuid.UUID,
    include_inactive: bool = Query(False),
    current_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """List active category/custom verification questions for a Found report (no expected answers)."""
    service = VerificationQuestionService(db)
    return await service.list_report_questions(
        report_id=report_id,
        include_inactive=include_inactive,
        current_user=current_user,
    )


@router.post(
    "/{report_id}/verification-questions",
    response_model=VerificationQuestionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_report_verification_question(
    report_id: uuid.UUID,
    payload: VerificationQuestionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Allow a Found report owner (or Super Admin) to add a custom verification question."""
    service = VerificationQuestionService(db)
    return await service.create_custom_question(
        report_id=report_id,
        user=current_user,
        question_text=payload.question_text,
        display_order=payload.display_order,
    )


@router.patch(
    "/{report_id}/verification-questions/{question_id}",
    response_model=VerificationQuestionResponse,
)
async def update_report_verification_question(
    report_id: uuid.UUID,
    question_id: uuid.UUID,
    payload: VerificationQuestionUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Allow a Found report owner (or Super Admin) to update or deactivate a question before claims lock it."""
    service = VerificationQuestionService(db)
    return await service.update_question(
        report_id=report_id,
        question_id=question_id,
        user=current_user,
        question_text=payload.question_text,
        is_active=payload.is_active,
        display_order=payload.display_order,
    )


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


@router.post(
    "/{report_id}/photos",
    response_model=ReportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_report_photos(
    report_id: uuid.UUID,
    files: list[UploadFile] = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload reference photographs for AI visual feature extraction."""
    if not files:
        raise ValidationError("At least one image file is required.")

    max_photos = settings.MAX_PHOTOS_PER_REPORT
    if len(files) > max_photos:
        raise ValidationError(f"Cannot upload more than {max_photos} photos at once.")

    uploaded_data = []
    for f in files:
        content = await StorageService.read_upload_bytes_limited(f)
        uploaded_data.append((content, f.filename or "image.jpg"))

    service = ReportService(db)
    return await service.add_photos_to_report(report_id, current_user, uploaded_data)


@router.delete("/{report_id}/photos/{photo_id}", response_model=ReportResponse)
async def delete_report_photo(
    report_id: uuid.UUID,
    photo_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a photograph from a report."""
    service = ReportService(db)
    return await service.delete_photo_from_report(report_id, photo_id, current_user)


@router.get("/photos/{photo_id}/file")
async def get_photo_file(
    photo_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    """Serve a report photograph file securely with permission and status enforcement."""
    stmt = (
        select(ReportPhotograph)
        .options(selectinload(ReportPhotograph.report))
        .where(ReportPhotograph.id == photo_id)
    )
    res = await db.execute(stmt)
    photo = res.scalar_one_or_none()

    if not photo:
        raise NotFoundError("Photo not found.")

    report = photo.report
    if report:
        # Enforce status and privacy protection:
        if report.status in [ReportStatus.CANCELLED, ReportStatus.CLOSED]:
            is_owner = current_user and str(current_user.id) == str(report.user_id)
            is_privileged = (
                current_user
                and current_user.role in [UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN]
            )
            if not (is_owner or is_privileged):
                raise ForbiddenError(
                    "You do not have permission to view photographs from this cancelled or closed report."
                )

    if photo.file_url.startswith("http://") or photo.file_url.startswith("https://"):
        return RedirectResponse(photo.file_url)

    def _resolve_local_photo() -> Path:
        upload_base = StorageService.get_upload_base_dir().resolve()
        full_path = (upload_base / photo.file_path).resolve()

        # Block path traversal attacks
        if not str(full_path).startswith(str(upload_base)):
            raise ForbiddenError("Invalid file path.")

        if not full_path.exists() or not full_path.is_file():
            raise NotFoundError("Photo file not found on disk.")

        return full_path

    full_path = await run_in_threadpool(_resolve_local_photo)

    return FileResponse(
        path=full_path,
        media_type=photo.content_type,
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get("/photos/{photo_id}/thumbnail")
async def get_photo_thumbnail(
    photo_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    """Serve a report photograph thumbnail securely with permission and status enforcement."""
    stmt = (
        select(ReportPhotograph)
        .options(selectinload(ReportPhotograph.report))
        .where(ReportPhotograph.id == photo_id)
    )
    res = await db.execute(stmt)
    photo = res.scalar_one_or_none()

    if not photo:
        raise NotFoundError("Photo not found.")

    report = photo.report
    if report:
        # Enforce status and privacy protection:
        if report.status in [ReportStatus.CANCELLED, ReportStatus.CLOSED]:
            is_owner = current_user and str(current_user.id) == str(report.user_id)
            is_privileged = (
                current_user
                and current_user.role in [UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN]
            )
            if not (is_owner or is_privileged):
                raise ForbiddenError(
                    "You do not have permission to view photographs from this cancelled or closed report."
                )

    if photo.thumbnail_url and (
        photo.thumbnail_url.startswith("http://")
        or photo.thumbnail_url.startswith("https://")
    ):
        return RedirectResponse(photo.thumbnail_url)

    def _resolve_local_thumbnail() -> Path:
        upload_base = StorageService.get_upload_base_dir().resolve()
        file_p = (upload_base / photo.file_path).resolve()

        # Block path traversal attacks
        if not str(file_p).startswith(str(upload_base)):
            raise ForbiddenError("Invalid file path.")

        thumb_p = file_p.parent / f"thumb_{file_p.name}"
        if thumb_p.exists() and thumb_p.is_file():
            return thumb_p

        if file_p.exists() and file_p.is_file():
            return file_p

        raise NotFoundError("Thumbnail not found on disk.")

    target_path = await run_in_threadpool(_resolve_local_thumbnail)
    return FileResponse(
        path=target_path,
        media_type=photo.content_type,
        headers={"Cache-Control": "public, max-age=86400"},
    )
