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
from app.models.user import AccountStatus, SecurityOfficerProfile, User, UserRole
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
            clean_badge = payload.badge_number.strip()
            dup = await db.execute(
                select(SecurityOfficerProfile).where(
                    SecurityOfficerProfile.badge_number == clean_badge,
                    SecurityOfficerProfile.user_id != officer.id,
                )
            )
            if dup.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Badge number is already assigned to another officer",
                )
            profile.badge_number = clean_badge

        await db.commit()
        await db.refresh(profile)
        return profile

    @staticmethod
    async def get_dashboard_summary(
        db: AsyncSession, officer: User
    ) -> dict:
        """Compute officer specific dashboard stats and case queue."""
        profile = await OfficerService.get_or_create_profile(db, officer.id)

        # Assigned claims (DB-derived active case counts across all open review states)
        assigned_c_res = await db.execute(
            select(func.count(Claim.id)).where(
                Claim.assigned_officer_id == officer.id,
                Claim.status.in_([ClaimStatus.UNDER_REVIEW, ClaimStatus.MORE_EVIDENCE_REQUIRED]),
            )
        )
        assigned_claims_count = assigned_c_res.scalar_one()

        total_active_assigned_res = await db.execute(
            select(func.count(Claim.id)).where(
                Claim.assigned_officer_id == officer.id,
                Claim.status.in_(
                    [
                        ClaimStatus.PENDING,
                        ClaimStatus.UNDER_REVIEW,
                        ClaimStatus.MORE_EVIDENCE_REQUIRED,
                    ]
                ),
            )
        )
        db_active_cases_count = int(total_active_assigned_res.scalar_one() or 0)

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
            "current_active_cases": db_active_cases_count,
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

        if claim.status in (
            ClaimStatus.APPROVED,
            ClaimStatus.REJECTED,
            ClaimStatus.APPEALED,
            ClaimStatus.RESOLVED,
            ClaimStatus.CANCELLED,
        ):
            detail = (
                "Appealed claims must be reassigned through the appeal reassignment workflow."
                if claim.status == ClaimStatus.APPEALED
                else f"Cannot assign claim in {claim.status.value} status"
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=detail,
            )

        lost_report = (
            await db.execute(select(Report).where(Report.id == claim.lost_report_id))
        ).scalar_one_or_none()
        found_report = (
            await db.execute(select(Report).where(Report.id == claim.found_report_id))
        ).scalar_one_or_none()

        is_assigner_conflicted = (
            str(claim.claimant_id) == str(assigner.id)
            or (lost_report and str(lost_report.user_id) == str(assigner.id))
            or (found_report and str(found_report.user_id) == str(assigner.id))
        )
        if is_assigner_conflicted and assigner.role != UserRole.SUPER_ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot assign or reassign a claim involving your own report or claim.",
            )

        if (
            claim.assigned_officer_id is not None
            and claim.assigned_officer_id != assigner.id
            and assigner.role != UserRole.SUPER_ADMIN
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the currently assigned officer or a Super Admin can reassign this claim",
            )

        officer_res = await db.execute(select(User).where(User.id == officer_id))
        target_officer = officer_res.scalar_one_or_none()
        if not target_officer:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Target officer not found",
            )
        if target_officer.role not in (
            UserRole.SECURITY_OFFICER,
            UserRole.SUPER_ADMIN,
        ):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Target assignee must be an accredited Security Officer or Super Admin",
            )
        if target_officer.status != AccountStatus.ACTIVE:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Target assignee account is not active.",
            )

        is_target_conflicted = (
            str(claim.claimant_id) == str(officer_id)
            or (lost_report and str(lost_report.user_id) == str(officer_id))
            or (found_report and str(found_report.user_id) == str(officer_id))
        )
        if is_target_conflicted:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot assign a claim to its claimant or associated report owner.",
            )

        previous_officer_id = claim.assigned_officer_id
        old_status = claim.status.value if hasattr(claim.status, "value") else str(claim.status)

        # Update claim assigned officer
        claim.assigned_officer_id = officer_id
        if claim.status == ClaimStatus.PENDING:
            claim.status = ClaimStatus.UNDER_REVIEW
        new_status = claim.status.value if hasattr(claim.status, "value") else str(claim.status)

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

        await db.flush()

        from app.services.audit_service import AuditService

        await AuditService.log_action(
            db=db,
            user_id=assigner.id,
            action="claim_officer_assigned",
            resource_type="claim",
            resource_id=claim.id,
            old_values={
                "status": old_status,
                "assigned_officer_id": str(previous_officer_id) if previous_officer_id else None,
            },
            new_values={
                "status": new_status,
                "assigned_officer_id": str(officer_id),
            },
            reason=notes or "Officer assigned for claim review",
            commit=False,
        )
        if old_status != new_status and new_status == ClaimStatus.UNDER_REVIEW.value:
            await AuditService.log_action(
                db=db,
                user_id=assigner.id,
                action="claim_review_started",
                resource_type="claim",
                resource_id=claim.id,
                old_values={"status": old_status},
                new_values={"status": new_status},
                reason="Review started upon officer assignment",
                commit=False,
            )

        # Keep officer active case counters synchronized
        for uid in {previous_officer_id, officer_id}:
            if uid is None:
                continue
            prof_res = await db.execute(
                select(SecurityOfficerProfile).where(SecurityOfficerProfile.user_id == uid)
            )
            off_prof = prof_res.scalar_one_or_none()
            if off_prof:
                active_cnt = await db.scalar(
                    select(func.count(Claim.id)).where(
                        Claim.assigned_officer_id == uid,
                        Claim.status.in_(
                            [
                                ClaimStatus.PENDING,
                                ClaimStatus.UNDER_REVIEW,
                                ClaimStatus.MORE_EVIDENCE_REQUIRED,
                            ]
                        ),
                    )
                )
                off_prof.current_active_cases = int(active_cnt or 0)

        await db.commit()
        await db.refresh(assignment)
        return assignment
