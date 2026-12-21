"""
FindNest Handover and Recovery Service.

Coordinates item handovers between claimants and finders, manages officer-assisted
or direct handovers, implements dual-party confirmation, creates recovery records,
and handles handover dispute resolution.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models.claim import Claim, ClaimStatus
from app.models.dispute import Dispute, DisputeStatus, DisputeType
from app.models.handover import (
    HandoverMethod,
    HandoverRecord,
    HandoverStatus,
    RecoveryRecord,
)
from app.models.report import Report, ReportStatus
from app.models.user import User, UserRole
from app.schemas.handover import (
    HandoverConfirmRequest,
    HandoverDisputeCreate,
    HandoverScheduleCreate,
)


SAFE_LOCATIONS = [
    {
        "name": "Cyberabad Police Commissionerate",
        "category": "Police Station",
        "state": "Telangana",
        "district": "Hyderabad",
        "address": "Gachibowli Main Rd, Jayabheri Pine Valley, Gachibowli, Hyderabad, Telangana 500032",
        "latitude": 17.4401,
        "longitude": 78.3489,
    },
    {
        "name": "Secunderabad Railway Station RPF Office",
        "category": "Transit Security",
        "state": "Telangana",
        "district": "Hyderabad",
        "address": "Platform 1, Secunderabad Railway Station, Hyderabad, Telangana 500003",
        "latitude": 17.4334,
        "longitude": 78.5045,
    },
    {
        "name": "Ameerpet Metro Station Customer Service Center",
        "category": "Transit Hub",
        "state": "Telangana",
        "district": "Hyderabad",
        "address": "Ameerpet Junction, Hyderabad, Telangana 500016",
        "latitude": 17.4375,
        "longitude": 78.4482,
    },
    {
        "name": "Vijayawada Central Bus Station (PNBS) Security Desk",
        "category": "Transit Security",
        "state": "Andhra Pradesh",
        "district": "Krishna",
        "address": "Pandit Nehru Bus Station, Vijayawada, Andhra Pradesh 520013",
        "latitude": 16.5103,
        "longitude": 80.6186,
    },
    {
        "name": "Visakhapatnam City Police Commissionerate",
        "category": "Police Station",
        "state": "Andhra Pradesh",
        "district": "Visakhapatnam",
        "address": "Suryabagh, Jagadamba Junction, Visakhapatnam, Andhra Pradesh 530002",
        "latitude": 17.7126,
        "longitude": 83.3031,
    },
]


class HandoverService:
    """Service handling handover scheduling, verification, and recovery workflows."""

    @staticmethod
    def get_safe_locations(
        state: str | None = None, district: str | None = None
    ) -> list[dict[str, Any]]:
        """Return list of recommended safe handover meeting points."""
        results = SAFE_LOCATIONS
        if state:
            results = [loc for loc in results if loc["state"].lower() == state.lower()]
        if district:
            results = [loc for loc in results if loc["district"].lower() == district.lower()]
        return results

    @staticmethod
    async def schedule_handover(
        db: AsyncSession,
        current_user: User,
        schedule_in: HandoverScheduleCreate,
    ) -> HandoverRecord:
        """Schedule a handover for an approved claim."""
        # Fetch claim
        result = await db.execute(
            select(Claim).where(Claim.id == schedule_in.claim_id)
        )
        claim = result.scalar_one_or_none()
        if not claim:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Claim not found",
            )

        # Retrieve lost and found reports to verify involvement
        lost_report_res = await db.execute(
            select(Report).where(Report.id == claim.lost_report_id)
        )
        lost_report = lost_report_res.scalar_one_or_none()

        found_report_res = await db.execute(
            select(Report).where(Report.id == claim.found_report_id)
        )
        found_report = found_report_res.scalar_one_or_none()

        is_claimant = current_user.id == claim.claimant_id
        is_lost_owner = lost_report and current_user.id == lost_report.user_id
        is_finder = found_report and current_user.id == found_report.user_id
        is_staff = current_user.role in (UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN)

        if not (is_claimant or is_lost_owner or is_finder or is_staff):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to schedule a handover for this claim",
            )

        # Claim must be approved or in recovery
        if claim.status not in (
            ClaimStatus.APPROVED,
            ClaimStatus.RESOLVED,
        ):
            # Check if pending/under review
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot schedule handover for claim in {claim.status.value} status. Must be approved first.",
            )

        # Check if active handover already exists
        handover_res = await db.execute(
            select(HandoverRecord).where(
                HandoverRecord.claim_id == claim.id,
                HandoverRecord.status.in_(
                    [HandoverStatus.SCHEDULED, HandoverStatus.IN_PROGRESS]
                ),
            )
        )
        existing_handover = handover_res.scalar_one_or_none()
        if existing_handover:
            # Reset prior confirmations when rescheduling a different date, time, location, or method
            schedule_changed = (
                existing_handover.method != schedule_in.method
                or existing_handover.scheduled_date != schedule_in.scheduled_date
                or existing_handover.scheduled_time != schedule_in.scheduled_time
                or existing_handover.location_description != schedule_in.location_description
            )
            existing_handover.method = schedule_in.method
            existing_handover.scheduled_date = schedule_in.scheduled_date
            existing_handover.scheduled_time = schedule_in.scheduled_time
            existing_handover.location_description = schedule_in.location_description
            existing_handover.location_lat = schedule_in.location_lat
            existing_handover.location_lon = schedule_in.location_lon
            if schedule_changed:
                existing_handover.owner_confirmed = False
                existing_handover.finder_confirmed = False
                existing_handover.status = HandoverStatus.SCHEDULED
            if schedule_in.notes:
                existing_handover.notes = schedule_in.notes
            await db.commit()
            await db.refresh(existing_handover)
            return existing_handover

        # Create new handover record
        officer_id = None
        if current_user.role == UserRole.SECURITY_OFFICER:
            officer_id = current_user.id

        handover = HandoverRecord(
            claim_id=claim.id,
            method=schedule_in.method,
            scheduled_date=schedule_in.scheduled_date,
            scheduled_time=schedule_in.scheduled_time,
            location_description=schedule_in.location_description,
            location_lat=schedule_in.location_lat,
            location_lon=schedule_in.location_lon,
            officer_id=officer_id,
            status=HandoverStatus.SCHEDULED,
            notes=schedule_in.notes,
        )
        db.add(handover)

        # Update reports status to RECOVERY_IN_PROGRESS
        if lost_report and lost_report.status == ReportStatus.ACTIVE:
            lost_report.status = ReportStatus.RECOVERY_IN_PROGRESS
        if found_report and found_report.status == ReportStatus.ACTIVE:
            found_report.status = ReportStatus.RECOVERY_IN_PROGRESS

        await db.flush()
        from app.services.audit_service import AuditService

        await AuditService.log_action(
            db=db,
            user_id=current_user.id,
            action="handover_scheduled",
            resource_type="handover",
            resource_id=handover.id,
            new_values={"claim_id": str(claim.id), "method": schedule_in.method.value},
            commit=False,
        )

        await db.commit()
        await db.refresh(handover)
        return handover

    @staticmethod
    async def get_handover_by_id(
        db: AsyncSession,
        handover_id: uuid.UUID,
        current_user: User,
    ) -> HandoverRecord:
        """Get handover by ID with access control."""
        res = await db.execute(
            select(HandoverRecord).where(HandoverRecord.id == handover_id)
        )
        handover = res.scalar_one_or_none()
        if not handover:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Handover record not found",
            )

        # Access check
        if current_user.role in (UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN):
            return handover

        # Check claim involvement
        claim_res = await db.execute(
            select(Claim).where(Claim.id == handover.claim_id)
        )
        claim = claim_res.scalar_one_or_none()
        if not claim:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Associated claim not found",
            )

        lost_res = await db.execute(
            select(Report).where(Report.id == claim.lost_report_id)
        )
        lost = lost_res.scalar_one_or_none()

        found_res = await db.execute(
            select(Report).where(Report.id == claim.found_report_id)
        )
        found = found_res.scalar_one_or_none()

        is_party = (
            current_user.id == claim.claimant_id
            or (lost and current_user.id == lost.user_id)
            or (found and current_user.id == found.user_id)
        )
        if not is_party:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this handover record",
            )

        return handover

    @staticmethod
    async def confirm_handover(
        db: AsyncSession,
        handover_id: uuid.UUID,
        current_user: User,
        payload: HandoverConfirmRequest,
    ) -> tuple[HandoverRecord, RecoveryRecord | None]:
        """Dual-party confirmation.
        
        When both owner and finder have confirmed (or security officer verifies),
        the handover transitions to COMPLETED, a RecoveryRecord is created, and
        the reports are marked RECOVERED.
        """
        # Auth & existence check first, then acquire deterministic row lock (HandoverRecord -> Claim)
        await HandoverService.get_handover_by_id(db, handover_id, current_user)

        locked_h_res = await db.execute(
            select(HandoverRecord)
            .where(HandoverRecord.id == handover_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        handover = locked_h_res.scalar_one_or_none()
        if not handover:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Handover record not found",
            )

        if handover.status in (
            HandoverStatus.COMPLETED,
            HandoverStatus.CANCELLED,
            HandoverStatus.DISPUTED,
            HandoverStatus.FAILED,
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot confirm handover in {handover.status.value} status",
            )

        claim_res = await db.execute(
            select(Claim)
            .where(Claim.id == handover.claim_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        claim = claim_res.scalar_one_or_none()
        if not claim:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated claim not found")

        lost_res = await db.execute(
            select(Report).where(Report.id == claim.lost_report_id)
        )
        lost = lost_res.scalar_one_or_none()

        found_res = await db.execute(
            select(Report).where(Report.id == claim.found_report_id)
        )
        found = found_res.scalar_one_or_none()

        if not lost or not found:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Associated reports not found")

        is_owner = current_user.id in (claim.claimant_id, lost.user_id)
        is_finder = current_user.id == found.user_id
        is_officer = current_user.role in (UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN)

        if not (is_owner or is_finder or is_officer):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to confirm this handover",
            )

        if is_owner:
            handover.owner_confirmed = True
        if is_finder:
            handover.finder_confirmed = True

        # If officer confirms an officer-coordinated handover, verify authority before completing
        if is_officer:
            if (
                handover.officer_id is not None
                and handover.officer_id != current_user.id
                and current_user.role != UserRole.SUPER_ADMIN
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Only the assigned officer or a Super Admin can confirm this handover",
                )
            handover.officer_id = handover.officer_id or current_user.id
            if handover.method == HandoverMethod.OFFICER_COORDINATED:
                handover.owner_confirmed = True
                handover.finder_confirmed = True

        recovery: RecoveryRecord | None = None
        now = datetime.now(timezone.utc)

        # Both confirmed -> Complete recovery atomically (only one concurrent transition wins)
        if handover.owner_confirmed and handover.finder_confirmed:
            updated_notes = (
                (handover.notes or "") + f"\nConfirmation note: {payload.notes}"
                if payload.notes
                else handover.notes
            )
            transition_res = await db.execute(
                update(HandoverRecord)
                .where(
                    HandoverRecord.id == handover.id,
                    HandoverRecord.status.in_(
                        [HandoverStatus.SCHEDULED, HandoverStatus.IN_PROGRESS]
                    ),
                )
                .values(
                    status=HandoverStatus.COMPLETED,
                    completed_at=now,
                    owner_confirmed=True,
                    finder_confirmed=True,
                    officer_id=handover.officer_id,
                    notes=updated_notes,
                )
            )
            if transition_res.rowcount != 1:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Handover has already been completed or updated concurrently",
                )
            handover.status = HandoverStatus.COMPLETED
            handover.completed_at = now
            handover.notes = updated_notes

            # Update claim status
            claim.status = ClaimStatus.RESOLVED

            # Update report statuses
            lost.status = ReportStatus.RECOVERED
            found.status = ReportStatus.RECOVERED

            from app.services.match_service import MatchService

            await MatchService.expire_matches_for_reports(db, [lost.id, found.id])

            # Check if recovery record already exists
            rec_res = await db.execute(
                select(RecoveryRecord).where(RecoveryRecord.handover_id == handover.id)
            )
            recovery = rec_res.scalar_one_or_none()
            if not recovery:
                recovery = RecoveryRecord(
                    lost_report_id=claim.lost_report_id,
                    found_report_id=claim.found_report_id,
                    claim_id=claim.id,
                    handover_id=handover.id,
                    recovery_notes=payload.notes or "Item successfully returned and confirmed by both parties.",
                    recovered_at=now,
                    verified_by=current_user.id if is_officer else None,
                )
                db.add(recovery)

            # Release any escrowed payment reward and award reputation
            from app.services.payment_service import PaymentService
            from app.services.wallet_service import WalletService

            await PaymentService.release_settlement(db, claim.id, commit=False)
            await WalletService.award_reputation_and_credits(
                db=db,
                user_id=found.user_id,
                points=25,
                credit_amount=Decimal("0.00"),
                reason="Finder reputation reward for confirmed item return",
                reference_type="handover_recovery",
                reference_id=handover.id,
                commit=False,
            )

            from app.services.audit_service import AuditService

            await AuditService.log_action(
                db=db,
                user_id=current_user.id,
                action="handover_completed",
                resource_type="handover",
                resource_id=handover.id,
                old_values={"status": "in_progress"},
                new_values={
                    "status": HandoverStatus.COMPLETED.value,
                    "claim_id": str(claim.id),
                    "lost_report_id": str(claim.lost_report_id),
                    "found_report_id": str(claim.found_report_id),
                },
                reason=payload.notes or "Handover confirmed and completed",
                commit=False,
            )
        else:
            handover.status = HandoverStatus.IN_PROGRESS
            if payload.notes:
                handover.notes = (handover.notes or "") + f"\nPartial confirmation note: {payload.notes}"

        await db.commit()
        await db.refresh(handover)
        if recovery:
            await db.refresh(recovery)

        return handover, recovery

    @staticmethod
    async def raise_dispute(
        db: AsyncSession,
        handover_id: uuid.UUID,
        current_user: User,
        payload: HandoverDisputeCreate,
    ) -> Dispute:
        """Raise a dispute during the handover process."""
        handover = await HandoverService.get_handover_by_id(db, handover_id, current_user)

        if handover.status in (
            HandoverStatus.COMPLETED,
            HandoverStatus.CANCELLED,
            HandoverStatus.DISPUTED,
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot raise a dispute on a handover in {handover.status.value} status",
            )

        handover.status = HandoverStatus.DISPUTED

        claim_res = await db.execute(
            select(Claim).where(Claim.id == handover.claim_id)
        )
        claim = claim_res.scalar_one_or_none()
        if claim:
            claim.status = ClaimStatus.UNDER_REVIEW

        dispute = Dispute(
            claim_id=handover.claim_id,
            handover_id=handover.id,
            raised_by=current_user.id,
            type=DisputeType.HANDOVER_DISPUTE,
            description=payload.description,
            status=DisputeStatus.OPEN,
            evidence_json=payload.evidence_json,
        )
        db.add(dispute)
        await db.commit()
        await db.refresh(dispute)
        await db.refresh(handover)
        return dispute

    @staticmethod
    async def list_handovers_for_user(
        db: AsyncSession,
        current_user: User,
    ) -> list[HandoverRecord]:
        """List handovers that the current user is a participant or officer in."""
        if current_user.role in (UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN):
            res = await db.execute(
                select(HandoverRecord).order_by(HandoverRecord.created_at.desc())
            )
            return list(res.scalars().all())

        # For individual users, find claims where user is claimant, lost owner, or finder
        lost_alias = aliased(Report)
        found_alias = aliased(Report)
        res = await db.execute(
            select(HandoverRecord)
            .join(Claim, HandoverRecord.claim_id == Claim.id)
            .join(lost_alias, Claim.lost_report_id == lost_alias.id)
            .join(found_alias, Claim.found_report_id == found_alias.id)
            .where(
                or_(
                    Claim.claimant_id == current_user.id,
                    lost_alias.user_id == current_user.id,
                    found_alias.user_id == current_user.id,
                )
            )
            .distinct()
            .order_by(HandoverRecord.created_at.desc())
        )
        return list(res.scalars().all())
