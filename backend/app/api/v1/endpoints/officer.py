"""
FindNest Security Officer Endpoints.

Handles officer dashboard telemetry, availability/duty management,
and case assignment tracking.
"""

from __future__ import annotations

import uuid
from typing import Any
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.deps import require_role
from app.core.exceptions import ValidationError
from app.models.claim import AppealStatus, Claim, ClaimAppeal, ClaimStatus, VerificationAnswer
from app.models.report import Report
from app.models.user import SecurityOfficerProfile, User, UserRole
from app.schemas.admin import OfficerAssignmentResponse, OfficerDutyUpdate
from app.schemas.claim import ClaimResponse
from app.schemas.common import MessageResponse
from app.services.claim_service import ClaimService
from app.services.officer_service import OfficerService

router = APIRouter()


class AssignCaseRequest(BaseModel):
    officer_id: uuid.UUID
    claim_id: uuid.UUID
    notes: str | None = None


@router.get("/dashboard")
async def get_officer_dashboard(
    current_officer: User = Depends(require_role(UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    """Retrieve security officer dashboard statistics and workload."""
    return await OfficerService.get_dashboard_summary(db, current_officer)


@router.post("/duty")
async def update_duty_status(
    payload: OfficerDutyUpdate,
    current_officer: User = Depends(require_role(UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Update officer availability status, jurisdiction district, and badge details."""
    profile = await OfficerService.update_duty_status(db, current_officer, payload)
    return {
        "success": True,
        "is_available": profile.is_available,
        "badge_number": profile.badge_number,
    }


@router.post("/assign", response_model=OfficerAssignmentResponse, status_code=status.HTTP_201_CREATED)
async def assign_case(
    payload: AssignCaseRequest,
    current_user: User = Depends(require_role(UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Assign or reassign a claim verification case to an officer."""
    return await OfficerService.assign_case(
        db, payload.officer_id, payload.claim_id, current_user, payload.notes
    )


@router.get("/cases", response_model=list[ClaimResponse])
async def list_assigned_cases(
    status_filter: str | None = Query(None),
    current_officer: User = Depends(require_role(UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve claims assigned to the current officer or available for pickup."""
    claim_service = ClaimService(db)
    stmt = (
        select(Claim)
        .options(
            selectinload(Claim.evidence),
            selectinload(Claim.answers).selectinload(VerificationAnswer.question),
            selectinload(Claim.appeals),
            selectinload(Claim.lost_report).selectinload(Report.private_details),
            selectinload(Claim.lost_report).selectinload(Report.photographs),
            selectinload(Claim.found_report).selectinload(Report.private_details),
            selectinload(Claim.found_report).selectinload(Report.photographs),
            selectinload(Claim.found_report).selectinload(Report.user),
        )
        .order_by(Claim.created_at.desc())
    )
    if current_officer.role == UserRole.SECURITY_OFFICER:
        appeal_subq = select(ClaimAppeal.claim_id).where(
            ClaimAppeal.assigned_reviewer_id == current_officer.id,
            ClaimAppeal.status.in_([AppealStatus.SUBMITTED.value, AppealStatus.UNDER_REVIEW.value]),
        )
        unassigned_appeal_subq = select(ClaimAppeal.claim_id).where(
            ClaimAppeal.assigned_reviewer_id.is_(None),
            ClaimAppeal.status.in_([AppealStatus.SUBMITTED.value, AppealStatus.UNDER_REVIEW.value]),
            or_(
                ClaimAppeal.original_reviewer_id.is_(None),
                ClaimAppeal.original_reviewer_id != current_officer.id,
            ),
        )
        stmt = stmt.where(
            or_(
                Claim.assigned_officer_id == current_officer.id,
                Claim.assigned_officer_id.is_(None),
                Claim.id.in_(appeal_subq),
                Claim.id.in_(unassigned_appeal_subq),
            )
        )
    if status_filter and status_filter != "all":
        try:
            parsed_status = ClaimStatus(status_filter.lower())
        except ValueError:
            raise ValidationError(f"Invalid claim status filter '{status_filter}'.")
        stmt = stmt.where(Claim.status == parsed_status)

    res = await db.execute(stmt.execution_options(populate_existing=True))
    claims = list(res.scalars().all())
    return [
        claim_service.serialize_claim(
            c,
            current_officer.id,
            is_staff=claim_service._is_authorized_reviewer(
                c, current_officer.id, current_officer.role
            ),
        )
        for c in claims
    ]
