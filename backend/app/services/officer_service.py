"""
FindNest Security Officer Service.

Manages officer profiles, case assignments, duty status, and district case feeds.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.claim import Claim, ClaimStatus
from app.models.handover import HandoverRecord, HandoverStatus
from app.models.officer import AssignmentStatus, OfficerAssignment
from app.models.report import Report, ReportStatus
from app.models.user import SecurityOfficerProfile, User, UserRole
from app.schemas.admin import OfficerDutyUpdate


class OfficerService:
    """Service handling Security Officer operations and assignment management."""

    @staticmethod
    async def get_or_create_profile(
        db: AsyncSession, officer_id: uuid.UUID
    ) -> SecurityOfficerProfile:
        """Fetch or initialize officer profile."""
        res = await db.execute(
            select(SecurityOfficerProfile).where(
                SecurityOfficerProfile.user_id == officer_id
            )
        )
        profile = res.scalar_one_or_none()
        if not profile:
            profile = SecurityOfficerProfile(
                user_id=officer_id,
                badge_number=f"SO-{uuid.uuid4().hex[:6].upper()}",
                is_available=True,
            )
            db.add(profile)
            await db.commit()
            await db.refresh(profile)
        return profile

    @staticmethod
    async def update_duty_status(
        db: AsyncSession, officer: User, payload: OfficerDutyUpdate
    ) -> SecurityOfficerProfile:
        """Update officer availability status or badge details."""
        profile = await OfficerService.get_or_create_profile(db, officer.id)
        if payload.is_available is not None:
            profile.is_available = payload.is_available
        if payload.badge_number:
            profile.badge_number = payload.badge_number

        await db.commit()
        await db.refresh(profile)
        return profile

    @staticmethod
    async def get_dashboard_summary(
        db: AsyncSession, officer: User
    ) -> dict:
        """Compute officer specific dashboard stats and case queue."""
        profile = await OfficerService.get_or_create_profile(db, officer.id)

        # Assigned claims
        assigned_c_res = await db.execute(
            select(func.count(Claim.id)).where(
                Claim.assigned_officer_id == officer.id,
                Claim.status.in_([ClaimStatus.UNDER_REVIEW, ClaimStatus.MORE_EVIDENCE_REQUIRED]),
            )
        )
        assigned_claims_count = assigned_c_res.scalar_one()

        # Pending unassigned claims
        pending_c_res = await db.execute(
            select(func.count(Claim.id)).where(
                Claim.status == ClaimStatus.PENDING,
                Claim.assigned_officer_id.is_(None),
            )
        )
        unassigned_claims_count = pending_c_res.scalar_one()

        # Scheduled handovers overseeing
        handovers_c_res = await db.execute(
            select(func.count(HandoverRecord.id)).where(
                HandoverRecord.officer_id == officer.id,
                HandoverRecord.status == HandoverStatus.SCHEDULED,
            )
        )
        overseeing_handovers = handovers_c_res.scalar_one()

        return {
            "officer_name": f"{officer.first_name} {officer.last_name}".strip(),
            "badge_number": profile.badge_number,
            "is_available": profile.is_available,
            "is_verified": profile.is_verified,
            "current_active_cases": profile.current_active_cases,
            "max_active_cases": profile.max_active_cases,
            "active_assigned_claims": assigned_claims_count,
            "pending_unassigned_claims": unassigned_claims_count,
            "overseeing_handovers": overseeing_handovers,
        }

    @staticmethod
    async def assign_case(
        db: AsyncSession,
        officer_id: uuid.UUID,
        claim_id: uuid.UUID,
        assigner: User,
        notes: str | None = None,
    ) -> OfficerAssignment:
        """Assign or reassign a claim to a security officer."""
        claim_res = await db.execute(select(Claim).where(Claim.id == claim_id))
        claim = claim_res.scalar_one_or_none()
        if not claim:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Claim not found",
            )

        # Update claim assigned officer
        claim.assigned_officer_id = officer_id
        if claim.status == ClaimStatus.PENDING:
            claim.status = ClaimStatus.UNDER_REVIEW

        # Record assignment
        assignment_res = await db.execute(
            select(OfficerAssignment).where(
                OfficerAssignment.officer_id == officer_id,
                OfficerAssignment.claim_id == claim_id,
            )
        )
        assignment = assignment_res.scalar_one_or_none()
        if not assignment:
            assignment = OfficerAssignment(
                officer_id=officer_id,
                claim_id=claim_id,
                assigned_by=assigner.id,
                status=AssignmentStatus.ACCEPTED,
                notes=notes,
            )
            db.add(assignment)
        else:
            assignment.status = AssignmentStatus.ACCEPTED
            assignment.notes = notes

        await db.commit()
        await db.refresh(assignment)
        return assignment
