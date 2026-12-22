"""
FindNest Ownership Claims Endpoints.
"""

import json
import math
import uuid
from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.exceptions import ValidationError
from app.models.user import User, UserRole
from app.schemas.claim import (
    AppealReassignRequest,
    AppealReviewRequest,
    ClaimAppealResponse,
    ClaimCreate,
    ClaimEvidenceCreate,
    ClaimEvidenceResponse,
    ClaimHistoryEntryResponse,
    ClaimResponse,
    ClaimUpdate,
    ReporterContactResponse,
    VerificationAnswerCreate,
)
from app.schemas.common import MessageResponse, PaginatedResponse
from app.services.claim_service import ClaimService
from app.services.storage_service import StorageService

router = APIRouter()


def _parse_answers_json(answers_json: str | None) -> list[VerificationAnswerCreate]:
    if not answers_json or not answers_json.strip():
        return []
    try:
        raw = json.loads(answers_json)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"Invalid answers JSON payload: {exc.msg}")
    if not isinstance(raw, list):
        raise ValidationError("answers_json must be a JSON array.")
    return [VerificationAnswerCreate.model_validate(item) for item in raw]


@router.post("/submit-with-evidence", response_model=ClaimResponse, status_code=status.HTTP_201_CREATED)
async def submit_claim_with_evidence(
    lost_report_id: uuid.UUID = Form(...),
    found_report_id: uuid.UUID = Form(...),
    match_id: uuid.UUID | None = Form(None),
    ownership_clues: str | None = Form(None),
    evidence_type: str = Form("ownership_proof"),
    answers_json: str | None = Form(None),
    files: list[UploadFile] = File(default=[]),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Submit a new ownership claim together with private clues and optional supporting proof files."""
    if len(files) > settings.MAX_PHOTOS_PER_REPORT:
        raise ValidationError(f"Cannot upload more than {settings.MAX_PHOTOS_PER_REPORT} evidence files at once.")

    uploaded_files: list[tuple[bytes, str]] = []
    for f in files:
        content = await StorageService.read_upload_bytes_limited(f)
        uploaded_files.append((content, f.filename or "evidence.jpg"))

    answers = _parse_answers_json(answers_json)
    service = ClaimService(db)
    return await service.submit_claim_with_evidence(
        claimant_id=current_user.id,
        lost_report_id=lost_report_id,
        found_report_id=found_report_id,
        match_id=match_id,
        ownership_clues=ownership_clues,
        evidence_type=evidence_type,
        answers=answers,
        uploaded_files=uploaded_files,
    )


@router.post("", response_model=ClaimResponse, status_code=status.HTTP_201_CREATED)
@router.post("/", response_model=ClaimResponse, status_code=status.HTTP_201_CREATED)
async def submit_claim(
    payload: ClaimCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Submit an ownership verification claim for a matched found item."""
    service = ClaimService(db)
    claim = await service.submit_claim(current_user.id, payload)
    return claim


@router.get("", response_model=PaginatedResponse[ClaimResponse])
@router.get("/", response_model=PaginatedResponse[ClaimResponse])
@router.get("/my", response_model=PaginatedResponse[ClaimResponse])
@router.get("/my-claims", response_model=PaginatedResponse[ClaimResponse])
async def list_user_claims(
    page: int = Query(1, ge=1),
    page_size: int | None = Query(None, ge=1, le=100),
    limit: int | None = Query(None, ge=1, le=100),
    all_claims: bool = Query(False, alias="all"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List ownership claims made by or against reports of the authenticated user, or all for staff."""
    size = limit or page_size or 20
    is_staff = (current_user.role in [UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN]) and all_claims
    service = ClaimService(db)
    items, total = await service.list_user_claims(
        user_id=current_user.id,
        page=page,
        page_size=size,
        is_staff=is_staff,
        user_role=current_user.role,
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


@router.get("/{claim_id}", response_model=ClaimResponse)
async def get_claim(
    claim_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve claim details with verification questions, evidence, and status."""
    service = ClaimService(db)
    is_staff = current_user.role in [UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN]
    return await service.get_claim_by_id(
        claim_id,
        current_user.id,
        is_staff=is_staff,
        user_role=current_user.role,
    )


@router.patch("/{claim_id}/review", response_model=ClaimResponse)
@router.post("/{claim_id}/review", response_model=ClaimResponse)
async def review_claim(
    claim_id: uuid.UUID,
    payload: ClaimUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Security Officer or Admin decision on claim validity."""
    service = ClaimService(db)
    return await service.review_claim(claim_id, current_user, payload)


@router.post("/{claim_id}/evidence", response_model=ClaimResponse, status_code=status.HTTP_201_CREATED)
async def submit_additional_claim_evidence(
    claim_id: uuid.UUID,
    evidence_type: str = Form("additional_proof"),
    description: str | None = Form(None),
    answers_json: str | None = Form(None),
    files: list[UploadFile] = File(default=[]),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Submit additional private evidence or verification answers when requested by an officer."""
    if len(files) > settings.MAX_PHOTOS_PER_REPORT:
        raise ValidationError(f"Cannot upload more than {settings.MAX_PHOTOS_PER_REPORT} evidence files at once.")

    uploaded_files: list[tuple[bytes, str]] = []
    for f in files:
        content = await StorageService.read_upload_bytes_limited(f)
        uploaded_files.append((content, f.filename or "evidence.jpg"))

    answers = _parse_answers_json(answers_json)
    service = ClaimService(db)
    return await service.submit_additional_evidence(
        claim_id=claim_id,
        claimant=current_user,
        evidence_type=evidence_type,
        description=description,
        answers=answers,
        uploaded_files=uploaded_files,
    )


@router.get("/{claim_id}/evidence/{evidence_id}/file")
async def get_claim_evidence_file(
    claim_id: uuid.UUID,
    evidence_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Download private claim evidence strictly for the claim owner or authorized staff."""
    service = ClaimService(db)
    data, content_type, filename = await service.get_evidence_file(
        claim_id=claim_id,
        evidence_id=evidence_id,
        current_user=current_user,
    )
    return Response(
        content=data,
        media_type=content_type,
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{claim_id}/reporter-contact", response_model=ReporterContactResponse)
async def get_approved_reporter_contact(
    claim_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Reveal the found-report reporter mobile number strictly after claim approval."""
    service = ClaimService(db)
    return await service.get_reporter_contact(claim_id=claim_id, current_user=current_user)


@router.post("/{claim_id}/appeal", response_model=ClaimAppealResponse, status_code=status.HTTP_201_CREATED)
async def submit_claim_appeal(
    claim_id: uuid.UUID,
    appeal_reason: str = Form(...),
    evidence_type: str = Form("appeal_evidence"),
    files: list[UploadFile] = File(default=[]),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Appeal a rejected claim with an explanation and optional supporting private proof files."""
    if len(files) > settings.MAX_PHOTOS_PER_REPORT:
        raise ValidationError(
            f"Cannot upload more than {settings.MAX_PHOTOS_PER_REPORT} evidence files at once."
        )
    uploaded_files: list[tuple[bytes, str]] = []
    for f in files:
        content = await StorageService.read_upload_bytes_limited(f)
        uploaded_files.append((content, f.filename or "appeal_evidence.jpg"))

    service = ClaimService(db)
    return await service.submit_appeal(
        claim_id=claim_id,
        claimant=current_user,
        appeal_reason=appeal_reason,
        evidence_type=evidence_type,
        uploaded_files=uploaded_files,
    )


@router.get("/{claim_id}/appeals", response_model=list[ClaimAppealResponse])
async def list_claim_appeals(
    claim_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List appeal records for a claim with strict authorization and redaction."""
    service = ClaimService(db)
    return await service.list_claim_appeals(claim_id=claim_id, current_user=current_user)


@router.post("/{claim_id}/appeals/{appeal_id}/reassign", response_model=ClaimAppealResponse)
async def reassign_claim_appeal(
    claim_id: uuid.UUID,
    appeal_id: uuid.UUID,
    payload: AppealReassignRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Assign or reassign an active appeal to a different authorized reviewer."""
    service = ClaimService(db)
    return await service.reassign_appeal(
        claim_id=claim_id,
        appeal_id=appeal_id,
        actor=current_user,
        payload=payload,
    )


@router.post("/{claim_id}/appeals/{appeal_id}/review", response_model=ClaimResponse)
async def review_claim_appeal(
    claim_id: uuid.UUID,
    appeal_id: uuid.UUID,
    payload: AppealReviewRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Second-level appeal review decision ('upheld' or 'overturned') with mandatory reason."""
    service = ClaimService(db)
    return await service.review_appeal(
        claim_id=claim_id,
        appeal_id=appeal_id,
        reviewer=current_user,
        payload=payload,
    )


@router.get("/{claim_id}/history", response_model=PaginatedResponse[ClaimHistoryEntryResponse])
async def get_claim_verification_history(
    claim_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve immutable, chronological, role-redacted verification history for a claim."""
    service = ClaimService(db)
    return await service.get_claim_history(
        claim_id=claim_id,
        current_user=current_user,
        page=page,
        page_size=page_size,
    )
