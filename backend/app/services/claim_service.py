"""
FindNest Claim Verification Service.

Manages ownership claim submissions, claimant evidence, verification Q&A,
Security Officer evaluation workflows, appeals, and handover unlocks.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.models.claim import (
    Claim,
    ClaimEvidence,
    ClaimStatus,
    VerificationAnswer,
    VerificationQuestion,
)
from app.models.match import AIMatch, MatchStatus
from app.models.message import Conversation, ConversationStatus
from app.models.report import Report, ReportStatus, ReportType
from app.models.user import SecurityOfficerProfile, User, UserRole
from app.schemas.claim import ClaimCreate, ClaimEvidenceCreate, ClaimUpdate


class ClaimService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def submit_claim(self, claimant_id: uuid.UUID, payload: ClaimCreate) -> Claim:
        """Submit an ownership verification claim against a found report."""
        # 1. Fetch lost and found reports
        lost_stmt = select(Report).where(Report.id == payload.lost_report_id)
        found_stmt = select(Report).where(Report.id == payload.found_report_id)

        lost_res = await self.db.execute(lost_stmt)
        found_res = await self.db.execute(found_stmt)

        lost_report = lost_res.scalar_one_or_none()
        found_report = found_res.scalar_one_or_none()

        if not lost_report or not found_report:
            raise NotFoundError("Lost or found report not found.")

        if lost_report.type != ReportType.LOST or found_report.type != ReportType.FOUND:
            raise ValidationError("Claims must link a Lost report to a Found report.")

        eligible_statuses = [ReportStatus.ACTIVE, ReportStatus.SUBMITTED]
        if lost_report.status not in eligible_statuses or found_report.status not in eligible_statuses:
            raise ValidationError("Both Lost and Found reports must be active to submit a claim.")

        # Claimant must be the owner of the lost report
        if lost_report.user_id != claimant_id:
            raise ForbiddenError("You can only submit claims for reports you submitted.")

        # Prevent claiming own found report
        if found_report.user_id == claimant_id:
            raise ValidationError("You cannot claim an item you reported finding.")

        # Prevent duplicate active claim for the same report pair by this claimant
        dup_claim_res = await self.db.execute(
            select(Claim).where(
                Claim.claimant_id == claimant_id,
                Claim.lost_report_id == payload.lost_report_id,
                Claim.found_report_id == payload.found_report_id,
                Claim.status.notin_([ClaimStatus.REJECTED, ClaimStatus.CANCELLED]),
            )
        )
        if dup_claim_res.scalars().first():
            raise ValidationError("An active claim already exists for this report pair.")

        # Validate match_id ownership/pairing if provided
        match_obj = None
        if payload.match_id:
            match_stmt = select(AIMatch).where(AIMatch.id == payload.match_id)
            match_res = await self.db.execute(match_stmt)
            match_obj = match_res.scalar_one_or_none()
            if not match_obj:
                raise NotFoundError("Referenced match record not found.")
            if (
                match_obj.lost_report_id != payload.lost_report_id
                or match_obj.found_report_id != payload.found_report_id
            ):
                raise ValidationError("Referenced match does not correspond to the submitted reports.")

        # Validate verification answer question IDs belong to the found report
        if payload.answers:
            q_ids = {ans.question_id for ans in payload.answers}
            q_res = await self.db.execute(
                select(VerificationQuestion.id).where(
                    VerificationQuestion.id.in_(q_ids),
                    VerificationQuestion.found_report_id == payload.found_report_id,
                )
            )
            valid_q_ids = set(q_res.scalars().all())
            if valid_q_ids != q_ids:
                raise ValidationError("One or more verification questions do not belong to the found report.")

        # Create Claim
        claim = Claim(
            lost_report_id=payload.lost_report_id,
            found_report_id=payload.found_report_id,
            claimant_id=claimant_id,
            match_id=payload.match_id,
            status=ClaimStatus.PENDING,
        )
        self.db.add(claim)
        await self.db.flush()

        # Add evidence line items
        for ev in payload.evidence:
            evidence_item = ClaimEvidence(
                claim_id=claim.id,
                evidence_type=ev.evidence_type,
                file_path=ev.file_path,
                file_url=ev.file_url,
                description=ev.description,
            )
            self.db.add(evidence_item)

        # Add verification answers
        for ans in payload.answers:
            ans_item = VerificationAnswer(
                question_id=ans.question_id,
                claim_id=claim.id,
                answer_text=ans.answer_text,
            )
            self.db.add(ans_item)

        # Update Match status to CLAIMED if match_id was provided
        if match_obj:
            match_obj.status = MatchStatus.CLAIMED

        await self.db.commit()
        return await self.get_claim_by_id(claim.id, current_user_id=claimant_id, is_staff=False)

    async def get_claim_by_id(
        self,
        claim_id: uuid.UUID,
        current_user_id: uuid.UUID,
        is_staff: bool = False,
    ) -> Claim:
        """Retrieve full claim with evidence and answers with permission checks."""
        stmt = (
            select(Claim)
            .options(
                selectinload(Claim.evidence),
                selectinload(Claim.answers),
                selectinload(Claim.lost_report),
                selectinload(Claim.found_report),
            )
            .where(Claim.id == claim_id)
        )
        res = await self.db.execute(stmt)
        claim = res.scalar_one_or_none()

        if not claim:
            raise NotFoundError("Claim not found.")

        # Access check
        if not is_staff:
            is_claimant = claim.claimant_id == current_user_id
            is_finder = claim.found_report and claim.found_report.user_id == current_user_id
            if not (is_claimant or is_finder):
                raise ForbiddenError("Unauthorized access to this claim.")

        if claim.lost_report:
            claim.item_title = claim.lost_report.item_name
        elif claim.found_report:
            claim.item_title = claim.found_report.item_name
        claim.handover_code = f"FN-{claim.id.hex[:4].upper()}"

        return claim

    async def list_user_claims(
        self,
        user_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        is_staff: bool = False,
    ) -> tuple[list[Claim], int]:
        """List claims made by the user, against user's found reports, or all claims for staff."""
        query = (
            select(Claim)
            .options(
                selectinload(Claim.evidence),
                selectinload(Claim.answers),
                selectinload(Claim.lost_report),
                selectinload(Claim.found_report),
            )
        )
        if not is_staff:
            query = query.outerjoin(Report, Claim.found_report_id == Report.id).where(
                or_(Claim.claimant_id == user_id, Report.user_id == user_id)
            )

        count_query = select(func.count()).select_from(query.distinct().subquery())
        total_res = await self.db.execute(count_query)
        total = total_res.scalar_one()

        query = query.distinct().order_by(Claim.submitted_at.desc()).offset((page - 1) * page_size).limit(page_size)
        items_res = await self.db.execute(query)
        items = list(items_res.scalars().all())

        for c in items:
            if c.lost_report:
                c.item_title = c.lost_report.item_name
            elif c.found_report:
                c.item_title = c.found_report.item_name
            c.handover_code = f"FN-{c.id.hex[:4].upper()}"

        return items, total

    async def review_claim(
        self,
        claim_id: uuid.UUID,
        officer: User,
        payload: ClaimUpdate,
    ) -> Claim:
        """Security Officer or Super Admin adjudication of claim validity."""
        if officer.role not in [UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN]:
            raise ForbiddenError("Only Security Officers or Administrators can review claims.")

        stmt = (
            select(Claim)
            .options(
                selectinload(Claim.evidence),
                selectinload(Claim.answers),
                selectinload(Claim.lost_report),
                selectinload(Claim.found_report),
            )
            .where(Claim.id == claim_id)
        )
        res = await self.db.execute(stmt)
        claim = res.scalar_one_or_none()

        if not claim:
            raise NotFoundError("Claim not found.")

        if claim.status in (ClaimStatus.RESOLVED, ClaimStatus.CANCELLED):
            raise ValidationError(f"Cannot review a claim that is already {claim.status.value}.")

        if claim.status == ClaimStatus.APPROVED and payload.status in (
            ClaimStatus.PENDING,
            ClaimStatus.UNDER_REVIEW,
            ClaimStatus.MORE_EVIDENCE_REQUIRED,
        ):
            raise ValidationError("Cannot revert an approved claim back to review status.")

        if payload.status == ClaimStatus.APPROVED:
            conflict_res = await self.db.execute(
                select(Claim.id).where(
                    Claim.id != claim.id,
                    Claim.status.in_([ClaimStatus.APPROVED, ClaimStatus.RESOLVED]),
                    or_(
                        Claim.found_report_id == claim.found_report_id,
                        Claim.lost_report_id == claim.lost_report_id,
                    ),
                )
            )
            if conflict_res.scalars().first():
                raise ValidationError("Another claim for one of these reports is already approved or resolved.")

        previous_officer_id = claim.assigned_officer_id
        claim.status = payload.status
        claim.reviewed_at = datetime.now(timezone.utc)
        claim.assigned_officer_id = officer.id

        if payload.officer_notes:
            claim.officer_notes = payload.officer_notes
        if payload.admin_notes and officer.role == UserRole.SUPER_ADMIN:
            claim.admin_notes = payload.admin_notes
        if payload.rejection_reason:
            claim.rejection_reason = payload.rejection_reason
        if payload.is_suspicious is not None:
            claim.is_suspicious = payload.is_suspicious

        # If claim is APPROVED:
        # 1. Update report states to RECOVERY_IN_PROGRESS
        # 2. Automatically create private Conversation between Claimant & Finder
        if payload.status == ClaimStatus.APPROVED:
            if claim.lost_report:
                claim.lost_report.status = ReportStatus.RECOVERY_IN_PROGRESS
            if claim.found_report:
                claim.found_report.status = ReportStatus.RECOVERY_IN_PROGRESS

            # Check if conversation already exists
            p1 = claim.claimant_id
            p2 = claim.found_report.user_id if claim.found_report else officer.id
            conv_stmt = select(Conversation).where(Conversation.claim_id == claim.id)
            conv_res = await self.db.execute(conv_stmt)
            if not conv_res.scalar_one_or_none():
                new_conv = Conversation(
                    claim_id=claim.id,
                    participant_1_id=p1,
                    participant_2_id=p2,
                    status=ConversationStatus.ACTIVE,
                )
                self.db.add(new_conv)
        elif payload.status == ClaimStatus.REJECTED and claim.match_id:
            m_res = await self.db.execute(select(AIMatch).where(AIMatch.id == claim.match_id))
            m_obj = m_res.scalar_one_or_none()
            if m_obj and m_obj.status == MatchStatus.CLAIMED:
                m_obj.status = MatchStatus.PENDING

        await self.db.flush()

        for uid in {previous_officer_id, officer.id}:
            if uid is None:
                continue
            prof_res = await self.db.execute(
                select(SecurityOfficerProfile).where(SecurityOfficerProfile.user_id == uid)
            )
            off_prof = prof_res.scalar_one_or_none()
            if off_prof:
                active_cnt = await self.db.scalar(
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

        await self.db.commit()
        return await self.get_claim_by_id(claim.id, current_user_id=officer.id, is_staff=True)
