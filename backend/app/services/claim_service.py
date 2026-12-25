"""
FindNest Claim Verification Service.

Manages ownership claim submissions, claimant evidence, verification Q&A,
Security Officer evaluation workflows, appeals, and handover unlocks.
"""

from __future__ import annotations

import json
import logging
import math
import uuid
from datetime import datetime, timezone
from urllib.parse import urlparse
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.models.audit import AuditLog
from app.models.claim import (
    AppealStatus,
    Claim,
    ClaimAppeal,
    ClaimEvidence,
    ClaimStatus,
    VerificationAnswer,
    VerificationQuestion,
)
from app.models.handover import HandoverRecord
from app.models.match import AIMatch, MatchStatus
from app.models.message import Conversation, ConversationStatus
from app.models.notification import NotificationType
from app.models.report import Report, ReportStatus, ReportType
from app.models.user import AccountStatus, SecurityOfficerProfile, User, UserRole
from app.schemas.claim import (
    AppealReassignRequest,
    AppealReviewRequest,
    ClaimAppealResponse,
    ClaimCreate,
    ClaimEvidenceCreate,
    ClaimEvidenceResponse,
    ClaimHistoryEntryResponse,
    ClaimReportSummary,
    ClaimResponse,
    ClaimUpdate,
    ReporterContactResponse,
    VerificationAnswerCreate,
    VerificationAnswerResponse,
)
from app.schemas.report import PrivateItemDetailResponse, ReportPhotoResponse
from app.services.audit_service import AuditService
from app.services.notification_service import NotificationService
from app.services.storage_service import StorageService

logger = logging.getLogger(__name__)


_HISTORY_LABELS: dict[str, str] = {
    "claim_submitted": "Claim Submitted",
    "claim_evidence_uploaded": "Initial Evidence Uploaded",
    "claim_verification_answers_submitted": "Verification Answers Submitted",
    "claim_officer_assigned": "Reviewer Assigned",
    "claim_review_started": "Review Started",
    "claim_more_evidence_requested": "Additional Evidence Requested",
    "claim_additional_evidence_submitted": "Additional Evidence Submitted",
    "claim_approved": "Claim Approved",
    "claim_rejected": "Claim Rejected",
    "claim_reviewed": "Claim Reviewed",
    "claim_appeal_submitted": "Appeal Submitted",
    "claim_appeal_reassigned": "Appeal Reassigned to Independent Reviewer",
    "claim_appeal_upheld": "Appeal Decided — Rejection Upheld",
    "claim_appeal_overturned": "Appeal Decided — Rejection Overturned",
    "claim_handover_unlocked": "Handover Workflow Unlocked",
    "handover_scheduled": "Safe Handover Scheduled",
    "handover_completed": "Handover Completed",
}

_FINDER_VISIBLE_HISTORY_ACTIONS: set[str] = {
    "claim_submitted",
    "claim_review_started",
    "claim_more_evidence_requested",
    "claim_approved",
    "claim_rejected",
    "claim_appeal_submitted",
    "claim_appeal_upheld",
    "claim_appeal_overturned",
    "claim_handover_unlocked",
    "handover_scheduled",
    "handover_completed",
}


class ClaimService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _claim_load_options(self):
        return (
            selectinload(Claim.evidence),
            selectinload(Claim.answers).selectinload(VerificationAnswer.question),
            selectinload(Claim.appeals),
            selectinload(Claim.lost_report).selectinload(Report.private_details),
            selectinload(Claim.lost_report).selectinload(Report.photographs),
            selectinload(Claim.found_report).selectinload(Report.private_details),
            selectinload(Claim.found_report).selectinload(Report.photographs),
            selectinload(Claim.found_report).selectinload(Report.user),
        )

    @staticmethod
    def _validate_external_evidence_url(raw_url: str | None) -> str | None:
        """Allow only HTTPS URLs with a valid hostname for client-supplied external evidence links."""
        if raw_url is None:
            return None
        cleaned = raw_url.strip()
        if not cleaned:
            return None
        parsed = urlparse(cleaned)
        if parsed.scheme.lower() != "https" or not parsed.netloc:
            raise ValidationError(
                "External evidence URLs must use the https:// scheme and include a valid host."
            )
        return cleaned

    @staticmethod
    def _get_active_appeal(claim: Claim) -> ClaimAppeal | None:
        for appeal in getattr(claim, "appeals", None) or []:
            status_val = appeal.status.value if hasattr(appeal.status, "value") else str(appeal.status)
            if status_val in (AppealStatus.SUBMITTED.value, AppealStatus.UNDER_REVIEW.value):
                return appeal
        return None

    @staticmethod
    def _is_conflict_party(claim: Claim, user_id: uuid.UUID) -> bool:
        """Return True if the user is personally involved as claimant, lost owner, or finder."""
        uid = str(user_id)
        if str(claim.claimant_id) == uid:
            return True
        if claim.lost_report and str(claim.lost_report.user_id) == uid:
            return True
        if claim.found_report and str(claim.found_report.user_id) == uid:
            return True
        return False

    @classmethod
    def _is_authorized_reviewer(
        cls,
        claim: Claim,
        user_id: uuid.UUID,
        user_role: UserRole | None,
    ) -> bool:
        """Return True only when user is an authorized, non-conflicted reviewer for this claim or its active appeal."""
        if user_role not in (UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN):
            return False
        if cls._is_conflict_party(claim, user_id):
            return False
        if user_role == UserRole.SUPER_ADMIN:
            return True

        uid = str(user_id)
        active_appeal = cls._get_active_appeal(claim)
        if active_appeal is not None:
            # On an appealed claim, allow the assigned second-level reviewer (or unassigned pool if not original reviewer)
            if active_appeal.assigned_reviewer_id is not None:
                return str(active_appeal.assigned_reviewer_id) == uid
            if (
                active_appeal.original_reviewer_id is not None
                and str(active_appeal.original_reviewer_id) == uid
            ):
                return False
            return True

        # Allow the second-level reviewer who handled the latest appeal on this claim to view it
        appeals = getattr(claim, "appeals", None) or []
        if appeals:
            latest = appeals[0]
            if (
                (latest.decided_by_id is not None and str(latest.decided_by_id) == uid)
                or (latest.assigned_reviewer_id is not None and str(latest.assigned_reviewer_id) == uid)
            ):
                return True

        return claim.assigned_officer_id is None or str(claim.assigned_officer_id) == uid

    @staticmethod
    def _serialize_appeal(
        appeal: ClaimAppeal,
        is_staff: bool,
        is_claimant: bool,
    ) -> ClaimAppealResponse:
        status_enum = (
            appeal.status
            if isinstance(appeal.status, AppealStatus)
            else AppealStatus(str(appeal.status))
        )
        can_see_reasons = is_staff or is_claimant
        return ClaimAppealResponse(
            id=appeal.id,
            claim_id=appeal.claim_id,
            appellant_id=appeal.appellant_id,
            status=status_enum,
            appeal_reason=appeal.appeal_reason if can_see_reasons else None,
            original_status=appeal.original_status,
            original_reviewer_id=appeal.original_reviewer_id if is_staff else None,
            original_rejection_reason=appeal.original_rejection_reason if can_see_reasons else None,
            original_reviewed_at=appeal.original_reviewed_at,
            assigned_reviewer_id=appeal.assigned_reviewer_id if is_staff else None,
            decided_by_id=appeal.decided_by_id if is_staff else None,
            decision_reason=appeal.decision_reason if can_see_reasons else None,
            decision_notes=appeal.decision_notes if is_staff else None,
            submitted_at=appeal.submitted_at,
            assigned_at=appeal.assigned_at,
            decided_at=appeal.decided_at,
        )

    @staticmethod
    def _can_claimant_appeal(claim: Claim, is_claimant: bool) -> bool:
        if not is_claimant or claim.status != ClaimStatus.REJECTED:
            return False
        for appeal in getattr(claim, "appeals", None) or []:
            status_val = appeal.status.value if hasattr(appeal.status, "value") else str(appeal.status)
            if status_val in (
                AppealStatus.SUBMITTED.value,
                AppealStatus.UNDER_REVIEW.value,
                AppealStatus.UPHELD.value,
            ):
                return False
        return True

    async def _validate_verification_answers(
        self,
        found_report_id: uuid.UUID,
        answers: list[VerificationAnswerCreate],
    ) -> None:
        if not answers:
            return
        q_ids_list = [ans.question_id for ans in answers]
        q_ids = set(q_ids_list)
        if len(q_ids) != len(q_ids_list):
            raise ValidationError("Duplicate verification question IDs are not allowed.")
        q_res = await self.db.execute(
            select(VerificationQuestion.id).where(
                VerificationQuestion.id.in_(q_ids),
                VerificationQuestion.report_id == found_report_id,
                VerificationQuestion.is_active == True,  # noqa: E712
            )
        )
        valid_q_ids = set(q_res.scalars().all())
        if valid_q_ids != q_ids:
            raise ValidationError(
                "One or more verification questions are inactive or do not belong to the found report."
            )
        for ans in answers:
            if not ans.answer_text or not ans.answer_text.strip():
                raise ValidationError("Verification answers cannot be blank.")

    def serialize_claim(
        self,
        claim: Claim,
        current_user_id: uuid.UUID,
        is_staff: bool = False,
    ) -> ClaimResponse:
        """Build an authorized ClaimResponse enforcing strict privacy redaction."""
        item_title = None
        if claim.lost_report:
            item_title = claim.lost_report.item_name
        elif claim.found_report:
            item_title = claim.found_report.item_name
        handover_code = f"FN-{claim.id.hex[:4].upper()}"

        is_claimant = str(claim.claimant_id) == str(current_user_id)
        effective_staff = bool(is_staff) and not self._is_conflict_party(claim, current_user_id)
        can_view_evidence = effective_staff or is_claimant
        is_approved_for_contact = (
            claim.status in (ClaimStatus.APPROVED, ClaimStatus.RESOLVED)
            and (is_claimant or effective_staff)
        )

        lost_summary: ClaimReportSummary | None = None
        if claim.lost_report:
            lr = claim.lost_report
            priv = (
                PrivateItemDetailResponse.model_validate(lr.private_details)
                if effective_staff and lr.private_details
                else None
            )
            lost_summary = ClaimReportSummary(
                id=lr.id,
                type=lr.type,
                status=lr.status,
                item_name=lr.item_name,
                brand=lr.brand,
                color=lr.color,
                model_name=lr.model_name,
                description=lr.description,
                state=lr.state,
                district=lr.district,
                city=lr.city,
                area=lr.area,
                landmark=lr.landmark,
                event_date=lr.event_date,
                photographs=[ReportPhotoResponse.model_validate(p) for p in (lr.photographs or [])],
                private_details=priv,
                reporter_phone=None,
            )

        found_summary: ClaimReportSummary | None = None
        reporter_contact: ReporterContactResponse | None = None
        if claim.found_report:
            fr = claim.found_report
            found_priv = (
                PrivateItemDetailResponse.model_validate(fr.private_details)
                if effective_staff and fr.private_details
                else None
            )
            found_summary = ClaimReportSummary(
                id=fr.id,
                type=fr.type,
                status=fr.status,
                item_name=fr.item_name,
                brand=fr.brand,
                color=fr.color,
                model_name=fr.model_name,
                description=fr.description,
                state=fr.state,
                district=fr.district,
                city=fr.city,
                area=fr.area,
                landmark=fr.landmark,
                event_date=fr.event_date,
                photographs=[ReportPhotoResponse.model_validate(p) for p in (fr.photographs or [])],
                private_details=found_priv,
                reporter_phone=fr.reporter_phone if effective_staff else None,
            )
            if is_approved_for_contact:
                reporter_user = getattr(fr, "user", None)
                reporter_name = (
                    f"{reporter_user.first_name} {reporter_user.last_name}".strip()
                    if reporter_user
                    else "Found Reporter"
                )
                reporter_contact = ReporterContactResponse(
                    claim_id=claim.id,
                    report_id=fr.id,
                    reporter_name=reporter_name or "Found Reporter",
                    reporter_phone=fr.reporter_phone,
                    approved_at=claim.reviewed_at,
                )

        ev_list = (
            [ClaimEvidenceResponse.model_validate(e) for e in (claim.evidence or [])]
            if can_view_evidence
            else []
        )
        ans_list = (
            [
                VerificationAnswerResponse(
                    id=a.id,
                    question_id=a.question_id,
                    claim_id=a.claim_id,
                    question_text=a.question.question_text if getattr(a, "question", None) else None,
                    answer_text=a.answer_text,
                    is_correct=a.is_correct,
                    submitted_at=a.submitted_at,
                )
                for a in (claim.answers or [])
            ]
            if can_view_evidence
            else []
        )
        appeal_list = [
            self._serialize_appeal(ap, is_staff=effective_staff, is_claimant=is_claimant)
            for ap in (getattr(claim, "appeals", None) or [])
        ]

        return ClaimResponse(
            id=claim.id,
            lost_report_id=claim.lost_report_id,
            found_report_id=claim.found_report_id,
            claimant_id=claim.claimant_id,
            match_id=claim.match_id,
            status=claim.status,
            assigned_officer_id=claim.assigned_officer_id if effective_staff else None,
            officer_notes=claim.officer_notes if (effective_staff or is_claimant) else None,
            admin_notes=claim.admin_notes if effective_staff else None,
            rejection_reason=claim.rejection_reason if (effective_staff or is_claimant) else None,
            is_suspicious=claim.is_suspicious if effective_staff else False,
            submitted_at=claim.submitted_at,
            reviewed_at=claim.reviewed_at,
            resolved_at=claim.resolved_at,
            item_title=item_title,
            handover_code=handover_code,
            can_appeal=self._can_claimant_appeal(claim, is_claimant),
            evidence=ev_list,
            answers=ans_list,
            appeals=appeal_list,
            lost_report=lost_summary,
            found_report=found_summary,
            reporter_contact=reporter_contact,
        )

    async def submit_claim(self, claimant_id: uuid.UUID, payload: ClaimCreate) -> ClaimResponse:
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

        # Validate verification answer question IDs and external evidence URLs before persisting
        await self._validate_verification_answers(payload.found_report_id, payload.answers)
        validated_evidence_urls = [
            self._validate_external_evidence_url(ev.file_url) for ev in payload.evidence
        ]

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

        # Add evidence line items (ignore client-supplied file_path to prevent arbitrary path injection)
        for ev, safe_url in zip(payload.evidence, validated_evidence_urls):
            evidence_item = ClaimEvidence(
                claim_id=claim.id,
                evidence_type=ev.evidence_type,
                file_path=None,
                file_url=safe_url,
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

        await AuditService.log_action(
            db=self.db,
            user_id=claimant_id,
            action="claim_submitted",
            resource_type="claim",
            resource_id=claim.id,
            new_values={
                "status": ClaimStatus.PENDING.value,
                "lost_report_id": str(payload.lost_report_id),
                "found_report_id": str(payload.found_report_id),
                "evidence_count": len(payload.evidence),
                "answers_count": len(payload.answers),
            },
            commit=False,
        )
        if payload.answers:
            await AuditService.log_action(
                db=self.db,
                user_id=claimant_id,
                action="claim_verification_answers_submitted",
                resource_type="claim",
                resource_id=claim.id,
                new_values={"answers_count": len(payload.answers)},
                commit=False,
            )

        await self.db.commit()
        return await self.get_claim_by_id(claim.id, current_user_id=claimant_id, is_staff=False)

    async def submit_claim_with_evidence(
        self,
        claimant_id: uuid.UUID,
        lost_report_id: uuid.UUID,
        found_report_id: uuid.UUID,
        match_id: uuid.UUID | None,
        ownership_clues: str | None,
        evidence_type: str,
        answers: list[VerificationAnswerCreate],
        uploaded_files: list[tuple[bytes, str]],
    ) -> ClaimResponse:
        """Create an ownership claim together with securely stored initial proof files."""
        clean_clues = ownership_clues.strip() if ownership_clues else ""
        if not clean_clues and not uploaded_files and not answers:
            raise ValidationError(
                "Please provide private ownership details or supporting evidence to submit a claim."
            )

        if len(uploaded_files) > settings.MAX_PHOTOS_PER_REPORT:
            raise ValidationError(
                f"Cannot upload more than {settings.MAX_PHOTOS_PER_REPORT} evidence files at once."
            )

        # Reuse submit_claim validations inside the transaction by constructing initial ClaimCreate
        initial_evidence: list[ClaimEvidenceCreate] = []
        if clean_clues and not uploaded_files:
            initial_evidence.append(
                ClaimEvidenceCreate(
                    evidence_type=evidence_type or "ownership_proof",
                    description=clean_clues,
                )
            )

        # Validate reports, ownership, duplicate claims, and answers first before storing files
        claim_payload = ClaimCreate(
            lost_report_id=lost_report_id,
            found_report_id=found_report_id,
            match_id=match_id,
            evidence=initial_evidence,
            answers=answers,
        )
        # Validate report constraints cleanly before saving any binary files
        lost_report = (
            await self.db.execute(select(Report).where(Report.id == lost_report_id))
        ).scalar_one_or_none()
        found_report = (
            await self.db.execute(select(Report).where(Report.id == found_report_id))
        ).scalar_one_or_none()
        if not lost_report or not found_report:
            raise NotFoundError("Lost or found report not found.")
        if lost_report.type != ReportType.LOST or found_report.type != ReportType.FOUND:
            raise ValidationError("Claims must link a Lost report to a Found report.")
        eligible_statuses = [ReportStatus.ACTIVE, ReportStatus.SUBMITTED]
        if lost_report.status not in eligible_statuses or found_report.status not in eligible_statuses:
            raise ValidationError("Both Lost and Found reports must be active to submit a claim.")
        if lost_report.user_id != claimant_id:
            raise ForbiddenError("You can only submit claims for reports you submitted.")
        if found_report.user_id == claimant_id:
            raise ValidationError("You cannot claim an item you reported finding.")
        dup_claim = (
            await self.db.execute(
                select(Claim).where(
                    Claim.claimant_id == claimant_id,
                    Claim.lost_report_id == lost_report_id,
                    Claim.found_report_id == found_report_id,
                    Claim.status.notin_([ClaimStatus.REJECTED, ClaimStatus.CANCELLED]),
                )
            )
        ).scalars().first()
        if dup_claim:
            raise ValidationError("An active claim already exists for this report pair.")

        match_obj = None
        if match_id:
            match_obj = (
                await self.db.execute(select(AIMatch).where(AIMatch.id == match_id))
            ).scalar_one_or_none()
            if not match_obj:
                raise NotFoundError("Referenced match record not found.")
            if (
                match_obj.lost_report_id != lost_report_id
                or match_obj.found_report_id != found_report_id
            ):
                raise ValidationError("Referenced match does not correspond to the submitted reports.")

        await self._validate_verification_answers(found_report_id, answers)

        claim = Claim(
            lost_report_id=lost_report_id,
            found_report_id=found_report_id,
            claimant_id=claimant_id,
            match_id=match_id,
            status=ClaimStatus.PENDING,
        )
        self.db.add(claim)
        await self.db.flush()

        saved_file_paths: list[str] = []
        try:
            for file_bytes, filename in uploaded_files:
                ev_id = uuid.uuid4()
                stored = await run_in_threadpool(
                    StorageService.save_private_evidence,
                    file_bytes,
                    filename,
                    claim.id,
                    ev_id,
                )
                saved_file_paths.append(stored["file_path"])
                self.db.add(
                    ClaimEvidence(
                        id=ev_id,
                        claim_id=claim.id,
                        evidence_type=evidence_type or "document",
                        file_path=stored["file_path"],
                        file_url=stored["file_url"],
                        description=clean_clues or filename,
                    )
                )

            if clean_clues and not uploaded_files:
                self.db.add(
                    ClaimEvidence(
                        claim_id=claim.id,
                        evidence_type=evidence_type or "ownership_proof",
                        description=clean_clues,
                    )
                )

            for ans in answers:
                self.db.add(
                    VerificationAnswer(
                        question_id=ans.question_id,
                        claim_id=claim.id,
                        answer_text=ans.answer_text,
                    )
                )

            if match_obj:
                match_obj.status = MatchStatus.CLAIMED

            await AuditService.log_action(
                db=self.db,
                user_id=claimant_id,
                action="claim_submitted",
                resource_type="claim",
                resource_id=claim.id,
                new_values={
                    "status": ClaimStatus.PENDING.value,
                    "lost_report_id": str(lost_report_id),
                    "found_report_id": str(found_report_id),
                    "files_count": len(uploaded_files),
                    "answers_count": len(answers),
                },
                commit=False,
            )
            if uploaded_files:
                await AuditService.log_action(
                    db=self.db,
                    user_id=claimant_id,
                    action="claim_evidence_uploaded",
                    resource_type="claim",
                    resource_id=claim.id,
                    new_values={"files_count": len(uploaded_files)},
                    commit=False,
                )
            if answers:
                await AuditService.log_action(
                    db=self.db,
                    user_id=claimant_id,
                    action="claim_verification_answers_submitted",
                    resource_type="claim",
                    resource_id=claim.id,
                    new_values={"answers_count": len(answers)},
                    commit=False,
                )
            await self.db.commit()
        except Exception:
            await self.db.rollback()
            for file_path in saved_file_paths:
                try:
                    await run_in_threadpool(StorageService.delete_private_evidence_file, file_path)
                except Exception as cleanup_exc:
                    logger.warning(
                        "Failed to clean up private claim evidence file %s after error: %s",
                        file_path,
                        cleanup_exc,
                    )
            raise
        return await self.get_claim_by_id(claim.id, current_user_id=claimant_id, is_staff=False)

    async def submit_additional_evidence(
        self,
        claim_id: uuid.UUID,
        claimant: User,
        evidence_type: str,
        description: str | None,
        answers: list[VerificationAnswerCreate],
        uploaded_files: list[tuple[bytes, str]],
    ) -> ClaimResponse:
        """Append additional evidence and answers when a claim is awaiting extra proof."""
        stmt = select(Claim).options(*self._claim_load_options()).where(Claim.id == claim_id)
        claim = (await self.db.execute(stmt)).scalar_one_or_none()
        if not claim:
            raise NotFoundError("Claim not found.")

        if str(claim.claimant_id) != str(claimant.id):
            raise ForbiddenError("Only the claim's original claimant can submit additional evidence.")

        if claim.status != ClaimStatus.MORE_EVIDENCE_REQUIRED:
            raise ValidationError(
                f"Additional evidence can only be submitted when a claim requests more evidence (current status: {claim.status.value})."
            )

        clean_desc = description.strip() if description else ""
        if not clean_desc and not uploaded_files and not answers:
            raise ValidationError("Please attach at least one evidence file, clue description, or verification answer.")

        if len(uploaded_files) > settings.MAX_PHOTOS_PER_REPORT:
            raise ValidationError(
                f"Cannot upload more than {settings.MAX_PHOTOS_PER_REPORT} evidence files per submission."
            )

        await self._validate_verification_answers(claim.found_report_id, answers)

        saved_file_paths: list[str] = []
        try:
            for file_bytes, filename in uploaded_files:
                ev_id = uuid.uuid4()
                stored = await run_in_threadpool(
                    StorageService.save_private_evidence,
                    file_bytes,
                    filename,
                    claim.id,
                    ev_id,
                )
                saved_file_paths.append(stored["file_path"])
                self.db.add(
                    ClaimEvidence(
                        id=ev_id,
                        claim_id=claim.id,
                        evidence_type=evidence_type or "additional_proof",
                        file_path=stored["file_path"],
                        file_url=stored["file_url"],
                        description=clean_desc or filename,
                    )
                )

            if clean_desc and not uploaded_files:
                self.db.add(
                    ClaimEvidence(
                        claim_id=claim.id,
                        evidence_type=evidence_type or "additional_proof",
                        description=clean_desc,
                    )
                )

            for ans in answers:
                self.db.add(
                    VerificationAnswer(
                        question_id=ans.question_id,
                        claim_id=claim.id,
                        answer_text=ans.answer_text,
                    )
                )

            old_status = claim.status.value
            claim.status = ClaimStatus.UNDER_REVIEW

            await AuditService.log_action(
                db=self.db,
                user_id=claimant.id,
                action="claim_additional_evidence_submitted",
                resource_type="claim",
                resource_id=claim.id,
                old_values={"status": old_status},
                new_values={
                    "status": ClaimStatus.UNDER_REVIEW.value,
                    "files_count": len(uploaded_files),
                    "answers_count": len(answers),
                },
                commit=False,
            )

            await self.db.commit()
        except Exception:
            await self.db.rollback()
            for file_path in saved_file_paths:
                try:
                    await run_in_threadpool(StorageService.delete_private_evidence_file, file_path)
                except Exception as cleanup_exc:
                    logger.warning(
                        "Failed to clean up private additional evidence file %s after error: %s",
                        file_path,
                        cleanup_exc,
                    )
            raise
        return await self.get_claim_by_id(claim.id, current_user_id=claimant.id, is_staff=False)

    async def get_evidence_file(
        self,
        claim_id: uuid.UUID,
        evidence_id: uuid.UUID,
        current_user: User,
    ) -> tuple[bytes, str, str]:
        """Authorize and fetch private evidence binary bytes for claimant or authorized reviewer only."""
        stmt = (
            select(Claim)
            .options(
                selectinload(Claim.lost_report),
                selectinload(Claim.found_report),
            )
            .where(Claim.id == claim_id)
        )
        claim = (await self.db.execute(stmt)).scalar_one_or_none()
        if not claim:
            raise NotFoundError("Claim not found.")

        is_authorized_reviewer = self._is_authorized_reviewer(
            claim, current_user.id, current_user.role
        )
        is_claimant = str(claim.claimant_id) == str(current_user.id)
        if not (is_claimant or is_authorized_reviewer):
            raise ForbiddenError("You are not authorized to access this private evidence.")

        ev = (
            await self.db.execute(
                select(ClaimEvidence).where(
                    ClaimEvidence.id == evidence_id,
                    ClaimEvidence.claim_id == claim_id,
                )
            )
        ).scalar_one_or_none()
        if not ev or not ev.file_path:
            raise NotFoundError("Evidence file not found.")

        data, content_type = await run_in_threadpool(
            StorageService.load_private_evidence_bytes, ev.file_path
        )
        filename = ev.file_path.split("/")[-1].split(":")[-1] or f"evidence_{evidence_id}"
        return data, content_type, filename

    async def get_reporter_contact(
        self,
        claim_id: uuid.UUID,
        current_user: User,
    ) -> ReporterContactResponse:
        """Expose Found reporter mobile number strictly after claim approval and to approved claimant or staff."""
        stmt = (
            select(Claim)
            .options(
                selectinload(Claim.lost_report),
                selectinload(Claim.found_report).selectinload(Report.user),
            )
            .where(Claim.id == claim_id)
        )
        claim = (await self.db.execute(stmt)).scalar_one_or_none()
        if not claim:
            raise NotFoundError("Claim not found.")

        is_authorized_reviewer = self._is_authorized_reviewer(
            claim, current_user.id, current_user.role
        )
        is_claimant = str(claim.claimant_id) == str(current_user.id)
        if not (is_claimant or is_authorized_reviewer):
            raise ForbiddenError("You are not authorized to access reporter contact details for this claim.")

        if claim.status not in (ClaimStatus.APPROVED, ClaimStatus.RESOLVED):
            raise ForbiddenError("Reporter contact details are available only after Security Officer approval.")

        if not claim.found_report:
            raise NotFoundError("Associated found report not found.")

        reporter_user = getattr(claim.found_report, "user", None)
        reporter_name = (
            f"{reporter_user.first_name} {reporter_user.last_name}".strip()
            if reporter_user
            else "Found Reporter"
        )
        return ReporterContactResponse(
            claim_id=claim.id,
            report_id=claim.found_report.id,
            reporter_name=reporter_name or "Found Reporter",
            reporter_phone=claim.found_report.reporter_phone,
            approved_at=claim.reviewed_at,
        )

    async def get_claim_by_id(
        self,
        claim_id: uuid.UUID,
        current_user_id: uuid.UUID,
        is_staff: bool = False,
        user_role: UserRole | None = None,
    ) -> ClaimResponse:
        """Retrieve full claim with evidence and answers with permission checks."""
        stmt = select(Claim).options(*self._claim_load_options()).where(Claim.id == claim_id)
        res = await self.db.execute(stmt.execution_options(populate_existing=True))
        claim = res.scalar_one_or_none()

        if not claim:
            raise NotFoundError("Claim not found.")

        is_claimant = str(claim.claimant_id) == str(current_user_id)
        is_finder = bool(claim.found_report and str(claim.found_report.user_id) == str(current_user_id))

        # Access check
        if user_role is not None:
            can_review = self._is_authorized_reviewer(claim, current_user_id, user_role)
            if user_role == UserRole.SUPER_ADMIN:
                pass
            elif user_role == UserRole.SECURITY_OFFICER:
                if not (can_review or is_claimant or is_finder):
                    raise ForbiddenError("You are not authorized to access this restricted case.")
            else:
                if not (is_claimant or is_finder):
                    raise ForbiddenError("Unauthorized access to this claim.")
            effective_staff = can_review
        else:
            if not is_staff and not (is_claimant or is_finder):
                raise ForbiddenError("Unauthorized access to this claim.")
            effective_staff = bool(is_staff) and not self._is_conflict_party(claim, current_user_id)

        return self.serialize_claim(claim, current_user_id=current_user_id, is_staff=effective_staff)

    async def list_user_claims(
        self,
        user_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
        is_staff: bool = False,
        user_role: UserRole | None = None,
    ) -> tuple[list[ClaimResponse], int]:
        """List claims made by the user, against user's found reports, or authorized queue for staff."""
        query = select(Claim).options(*self._claim_load_options())
        if is_staff and user_role == UserRole.SECURITY_OFFICER:
            appeal_subq = select(ClaimAppeal.claim_id).where(
                ClaimAppeal.assigned_reviewer_id == user_id,
                ClaimAppeal.status.in_([AppealStatus.SUBMITTED.value, AppealStatus.UNDER_REVIEW.value]),
            )
            unassigned_appeal_subq = select(ClaimAppeal.claim_id).where(
                ClaimAppeal.assigned_reviewer_id.is_(None),
                ClaimAppeal.status.in_([AppealStatus.SUBMITTED.value, AppealStatus.UNDER_REVIEW.value]),
                or_(
                    ClaimAppeal.original_reviewer_id.is_(None),
                    ClaimAppeal.original_reviewer_id != user_id,
                ),
            )
            query = query.outerjoin(Report, Claim.found_report_id == Report.id).where(
                or_(
                    Claim.assigned_officer_id == user_id,
                    Claim.assigned_officer_id.is_(None),
                    Claim.id.in_(appeal_subq),
                    Claim.id.in_(unassigned_appeal_subq),
                    Claim.claimant_id == user_id,
                    Report.user_id == user_id,
                )
            )
        elif not is_staff:
            query = query.outerjoin(Report, Claim.found_report_id == Report.id).where(
                or_(Claim.claimant_id == user_id, Report.user_id == user_id)
            )

        count_query = select(func.count()).select_from(query.distinct().subquery())
        total_res = await self.db.execute(count_query)
        total = total_res.scalar_one()

        query = query.distinct().order_by(Claim.submitted_at.desc()).offset((page - 1) * page_size).limit(page_size)
        items_res = await self.db.execute(query)
        items = list(items_res.scalars().all())

        serialized = []
        for c in items:
            if user_role is not None:
                effective_staff = is_staff and self._is_authorized_reviewer(c, user_id, user_role)
            else:
                effective_staff = bool(is_staff) and not self._is_conflict_party(c, user_id)
            serialized.append(
                self.serialize_claim(c, current_user_id=user_id, is_staff=effective_staff)
            )
        return serialized, total

    async def review_claim(
        self,
        claim_id: uuid.UUID,
        officer: User,
        payload: ClaimUpdate,
    ) -> ClaimResponse:
        """Security Officer or Super Admin adjudication of claim validity."""
        if officer.role not in [UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN]:
            raise ForbiddenError("Only Security Officers or Administrators can review claims.")

        stmt = select(Claim).options(*self._claim_load_options()).where(Claim.id == claim_id)
        res = await self.db.execute(stmt.execution_options(populate_existing=True))
        claim = res.scalar_one_or_none()

        if not claim:
            raise NotFoundError("Claim not found.")

        if str(claim.claimant_id) == str(officer.id) or (
            claim.lost_report and str(claim.lost_report.user_id) == str(officer.id)
        ):
            raise ForbiddenError("You cannot review or approve your own claim.")

        if claim.found_report and str(claim.found_report.user_id) == str(officer.id):
            raise ForbiddenError("Found report owners cannot adjudicate claims against their own found reports.")

        if (
            officer.role == UserRole.SECURITY_OFFICER
            and claim.assigned_officer_id is not None
            and str(claim.assigned_officer_id) != str(officer.id)
        ):
            raise ForbiddenError("This case is assigned to another Security Officer.")

        if claim.status in (ClaimStatus.RESOLVED, ClaimStatus.CANCELLED):
            raise ValidationError(f"Cannot review a claim that is already {claim.status.value}.")

        if claim.status == ClaimStatus.APPEALED:
            raise ValidationError(
                "This claim is under appeal. Use the second-level appeal review endpoint to decide it."
            )

        if payload.status == ClaimStatus.APPEALED:
            raise ValidationError(
                "Claims cannot be moved to appealed status via officer review. The claimant must submit an appeal."
            )

        if payload.status == ClaimStatus.REJECTED:
            effective_reason = (payload.rejection_reason or payload.officer_notes or "").strip()
            if not effective_reason:
                raise ValidationError("A rejection reason is required when rejecting a claim.")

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

        old_status = claim.status.value if hasattr(claim.status, "value") else str(claim.status)
        previous_officer_id = claim.assigned_officer_id
        claim.status = payload.status
        claim.reviewed_at = datetime.now(timezone.utc)
        claim.assigned_officer_id = officer.id

        if payload.officer_notes:
            claim.officer_notes = payload.officer_notes
        if payload.admin_notes and officer.role == UserRole.SUPER_ADMIN:
            claim.admin_notes = payload.admin_notes
        if payload.rejection_reason:
            claim.rejection_reason = payload.rejection_reason.strip()
        elif payload.status == ClaimStatus.REJECTED and payload.officer_notes:
            claim.rejection_reason = payload.officer_notes.strip()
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

        action_map = {
            ClaimStatus.APPROVED: "claim_approved",
            ClaimStatus.REJECTED: "claim_rejected",
            ClaimStatus.MORE_EVIDENCE_REQUIRED: "claim_more_evidence_requested",
            ClaimStatus.UNDER_REVIEW: "claim_review_started",
        }
        audit_action = action_map.get(payload.status, "claim_reviewed")
        await AuditService.log_action(
            db=self.db,
            user_id=officer.id,
            action=audit_action,
            resource_type="claim",
            resource_id=claim.id,
            old_values={"status": old_status},
            new_values={
                "status": payload.status.value,
                "is_suspicious": claim.is_suspicious,
            },
            reason=claim.rejection_reason if payload.status == ClaimStatus.REJECTED else payload.officer_notes,
            commit=False,
        )
        if payload.status == ClaimStatus.APPROVED:
            await AuditService.log_action(
                db=self.db,
                user_id=officer.id,
                action="claim_handover_unlocked",
                resource_type="claim",
                resource_id=claim.id,
                old_values={"status": old_status},
                new_values={"status": ClaimStatus.APPROVED.value},
                reason="Handover workflow unlocked after ownership approval.",
                commit=False,
            )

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

    # ── Claim Appeal & Second-Level Review ────────────────────────────────────

    async def _find_independent_reviewer(
        self,
        claim: Claim,
        original_reviewer_id: uuid.UUID | None,
    ) -> uuid.UUID | None:
        """Select an available Security Officer who is neither conflicted nor the original reviewer."""
        excluded_ids = {str(claim.claimant_id)}
        if claim.lost_report:
            excluded_ids.add(str(claim.lost_report.user_id))
        if claim.found_report:
            excluded_ids.add(str(claim.found_report.user_id))
        if original_reviewer_id is not None:
            excluded_ids.add(str(original_reviewer_id))

        availability_rank = case(
            (SecurityOfficerProfile.is_available == True, 0),  # noqa: E712
            (SecurityOfficerProfile.id.is_(None), 1),
            else_=2,
        )
        res = await self.db.execute(
            select(User)
            .outerjoin(SecurityOfficerProfile, SecurityOfficerProfile.user_id == User.id)
            .where(
                User.role == UserRole.SECURITY_OFFICER,
                User.status == AccountStatus.ACTIVE,
            )
            .order_by(availability_rank.asc(), User.created_at.asc())
        )
        candidates = [u for u in res.scalars().all() if str(u.id) not in excluded_ids]
        return candidates[0].id if candidates else None

    async def submit_appeal(
        self,
        claim_id: uuid.UUID,
        claimant: User,
        appeal_reason: str,
        evidence_type: str,
        uploaded_files: list[tuple[bytes, str]],
    ) -> ClaimAppealResponse:
        """Submit a claimant appeal on a rejected claim, preserving original rejection and evidence."""
        clean_reason = (appeal_reason or "").strip()
        if len(clean_reason) < 10:
            raise ValidationError("Please provide an appeal explanation of at least 10 characters.")
        if len(uploaded_files) > settings.MAX_PHOTOS_PER_REPORT:
            raise ValidationError(
                f"Cannot upload more than {settings.MAX_PHOTOS_PER_REPORT} evidence files with an appeal."
            )

        stmt = (
            select(Claim)
            .options(*self._claim_load_options())
            .where(Claim.id == claim_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        claim = (await self.db.execute(stmt)).scalar_one_or_none()
        if not claim:
            raise NotFoundError("Claim not found.")

        if str(claim.claimant_id) != str(claimant.id):
            raise ForbiddenError("Only the original claimant can appeal a rejected claim.")

        if claim.status != ClaimStatus.REJECTED:
            raise ValidationError(
                f"Only rejected claims can be appealed (current status: {claim.status.value})."
            )

        existing_appeals = list(
            (
                await self.db.execute(
                    select(ClaimAppeal).where(ClaimAppeal.claim_id == claim.id)
                )
            ).scalars().all()
        )
        for existing in existing_appeals:
            ev = existing.status.value if hasattr(existing.status, "value") else str(existing.status)
            if ev in (AppealStatus.SUBMITTED.value, AppealStatus.UNDER_REVIEW.value):
                raise ValidationError("An active appeal is already pending review for this claim.")
            if ev == AppealStatus.UPHELD.value:
                raise ValidationError("This claim's rejection has already been upheld on appeal.")

        original_reviewer_id = claim.assigned_officer_id
        independent_reviewer_id = await self._find_independent_reviewer(claim, original_reviewer_id)
        now = datetime.now(timezone.utc)

        appeal = ClaimAppeal(
            claim_id=claim.id,
            appellant_id=claimant.id,
            status=AppealStatus.UNDER_REVIEW if independent_reviewer_id else AppealStatus.SUBMITTED,
            appeal_reason=clean_reason,
            original_status=ClaimStatus.REJECTED.value,
            original_reviewer_id=original_reviewer_id,
            original_rejection_reason=claim.rejection_reason or claim.officer_notes,
            original_reviewed_at=claim.reviewed_at,
            assigned_reviewer_id=independent_reviewer_id,
            submitted_at=now,
            assigned_at=now if independent_reviewer_id else None,
        )
        self.db.add(appeal)

        try:
            await self.db.flush()
        except IntegrityError:
            await self.db.rollback()
            raise ValidationError("An active appeal is already pending review for this claim.")

        # Attach optional private appeal evidence without removing any previous evidence.
        # If any subsequent file save fails, clean up previously saved files and roll back.
        saved_file_paths: list[str] = []
        try:
            for file_bytes, filename in uploaded_files:
                ev_id = uuid.uuid4()
                stored = await run_in_threadpool(
                    StorageService.save_private_evidence,
                    file_bytes,
                    filename,
                    claim.id,
                    ev_id,
                )
                saved_file_paths.append(stored["file_path"])
                self.db.add(
                    ClaimEvidence(
                        id=ev_id,
                        claim_id=claim.id,
                        evidence_type=evidence_type or "appeal_evidence",
                        file_path=stored["file_path"],
                        file_url=stored["file_url"],
                        description=f"Appeal proof: {filename}",
                    )
                )
        except Exception:
            await self.db.rollback()
            for file_path in saved_file_paths:
                try:
                    await run_in_threadpool(StorageService.delete_private_evidence_file, file_path)
                except Exception as cleanup_exc:
                    logger.warning(
                        "Failed to clean up private appeal evidence file %s after upload error: %s",
                        file_path,
                        cleanup_exc,
                    )
            raise

        old_status = claim.status.value
        claim.status = ClaimStatus.APPEALED

        await AuditService.log_action(
            db=self.db,
            user_id=claimant.id,
            action="claim_appeal_submitted",
            resource_type="claim",
            resource_id=claim.id,
            old_values={"status": old_status},
            new_values={
                "status": ClaimStatus.APPEALED.value,
                "appeal_id": str(appeal.id),
                "appeal_status": appeal.status.value if hasattr(appeal.status, "value") else str(appeal.status),
                "assigned_reviewer_id": str(independent_reviewer_id) if independent_reviewer_id else None,
                "files_count": len(uploaded_files),
            },
            reason=clean_reason,
            commit=False,
        )
        if independent_reviewer_id is not None:
            await AuditService.log_action(
                db=self.db,
                user_id=None,
                action="claim_appeal_reassigned",
                resource_type="claim",
                resource_id=claim.id,
                old_values={"assigned_officer_id": str(original_reviewer_id) if original_reviewer_id else None},
                new_values={
                    "status": ClaimStatus.APPEALED.value,
                    "appeal_id": str(appeal.id),
                    "assigned_reviewer_id": str(independent_reviewer_id),
                },
                reason="Auto-assigned to an independent second-level reviewer.",
                commit=False,
            )

        claim_id_val = claim.id
        claimant_id_val = claimant.id
        await self.db.commit()
        await self.db.refresh(appeal)
        appeal_response = self._serialize_appeal(appeal, is_staff=False, is_claimant=True)

        notif_service = NotificationService(self.db)
        try:
            await notif_service.create_notification(
                user_id=claimant_id_val,
                title="Claim Appeal Received",
                message="Your appeal has been submitted for independent second-level review.",
                notification_type=NotificationType.CLAIM_UPDATED,
                reference_type="claim",
                reference_id=claim_id_val,
            )
        except Exception as exc:
            await self.db.rollback()
            logger.warning(
                "Failed to send appeal submission notification for claim %s: %s",
                claim_id_val,
                exc,
            )

        if independent_reviewer_id is not None:
            try:
                await notif_service.create_notification(
                    user_id=independent_reviewer_id,
                    title="Second-Level Appeal Assigned",
                    message="An ownership claim appeal has been assigned to you for independent review.",
                    notification_type=NotificationType.CLAIM_UPDATED,
                    reference_type="claim",
                    reference_id=claim_id_val,
                )
            except Exception as exc:
                await self.db.rollback()
                logger.warning(
                    "Failed to notify assigned appeal reviewer %s for claim %s: %s",
                    independent_reviewer_id,
                    claim_id_val,
                    exc,
                )

        return appeal_response

    async def list_claim_appeals(
        self,
        claim_id: uuid.UUID,
        current_user: User,
    ) -> list[ClaimAppealResponse]:
        """List appeal records for a claim with role-appropriate redaction."""
        stmt = select(Claim).options(*self._claim_load_options()).where(Claim.id == claim_id)
        claim = (await self.db.execute(stmt.execution_options(populate_existing=True))).scalar_one_or_none()
        if not claim:
            raise NotFoundError("Claim not found.")

        is_claimant = str(claim.claimant_id) == str(current_user.id)
        is_finder = bool(claim.found_report and str(claim.found_report.user_id) == str(current_user.id))
        is_reviewer = self._is_authorized_reviewer(claim, current_user.id, current_user.role)

        if not (is_claimant or is_finder or is_reviewer or current_user.role == UserRole.SUPER_ADMIN):
            raise ForbiddenError("You are not authorized to view appeals for this claim.")

        effective_staff = is_reviewer
        return [
            self._serialize_appeal(ap, is_staff=effective_staff, is_claimant=is_claimant)
            for ap in (claim.appeals or [])
        ]

    async def reassign_appeal(
        self,
        claim_id: uuid.UUID,
        appeal_id: uuid.UUID,
        actor: User,
        payload: AppealReassignRequest,
    ) -> ClaimAppealResponse:
        """Assign or reassign an active appeal to a different authorized non-conflicted reviewer."""
        if actor.role not in (UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN):
            raise ForbiddenError("Only Security Officers or Administrators can reassign appeals.")

        stmt = (
            select(Claim)
            .options(*self._claim_load_options())
            .where(Claim.id == claim_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        claim = (await self.db.execute(stmt)).scalar_one_or_none()
        if not claim:
            raise NotFoundError("Claim not found.")

        appeal = (
            await self.db.execute(
                select(ClaimAppeal)
                .where(
                    ClaimAppeal.id == appeal_id,
                    ClaimAppeal.claim_id == claim_id,
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
        if not appeal:
            raise NotFoundError("Appeal not found for this claim.")

        if claim.status != ClaimStatus.APPEALED:
            raise ValidationError(
                f"Cannot reassign appeal while claim is in {claim.status.value} status."
            )

        status_val = appeal.status.value if hasattr(appeal.status, "value") else str(appeal.status)
        if status_val not in (AppealStatus.SUBMITTED.value, AppealStatus.UNDER_REVIEW.value):
            raise ValidationError(f"Cannot reassign an appeal in {status_val} status.")

        if actor.role != UserRole.SUPER_ADMIN:
            if self._is_conflict_party(claim, actor.id):
                raise ForbiddenError("You cannot reassign an appeal involving your own report or claim.")
            if appeal.original_reviewer_id and str(appeal.original_reviewer_id) == str(actor.id):
                raise ForbiddenError("The original reviewer cannot reassign their own rejected decision.")
            if appeal.assigned_reviewer_id and str(appeal.assigned_reviewer_id) != str(actor.id):
                raise ForbiddenError("Only the assigned reviewer or a Super Admin can reassign this appeal.")

        target = (
            await self.db.execute(select(User).where(User.id == payload.reviewer_id))
        ).scalar_one_or_none()
        if not target or target.role not in (UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN):
            raise ValidationError("Target appeal reviewer must be an accredited Security Officer or Super Admin.")
        if target.status != AccountStatus.ACTIVE:
            raise ValidationError("Target appeal reviewer account is not active.")

        if self._is_conflict_party(claim, target.id):
            raise ForbiddenError("Cannot assign an appeal to the claimant or either report owner.")

        if (
            appeal.original_reviewer_id
            and str(appeal.original_reviewer_id) == str(target.id)
            and target.role != UserRole.SUPER_ADMIN
        ):
            raise ForbiddenError("An appeal must be assigned to a different reviewer than the original reviewer.")

        old_reviewer_id = appeal.assigned_reviewer_id
        appeal.assigned_reviewer_id = target.id
        appeal.assigned_at = datetime.now(timezone.utc)
        appeal.status = AppealStatus.UNDER_REVIEW

        await AuditService.log_action(
            db=self.db,
            user_id=actor.id,
            action="claim_appeal_reassigned",
            resource_type="claim",
            resource_id=claim.id,
            old_values={
                "status": claim.status.value,
                "assigned_reviewer_id": str(old_reviewer_id) if old_reviewer_id else None,
            },
            new_values={
                "status": claim.status.value,
                "appeal_id": str(appeal.id),
                "assigned_reviewer_id": str(target.id),
            },
            reason=payload.notes or "Appeal assigned to independent second-level reviewer.",
            commit=False,
        )

        claim_id_val = claim.id
        target_id_val = target.id
        await self.db.commit()
        await self.db.refresh(appeal)
        appeal_response = self._serialize_appeal(appeal, is_staff=True, is_claimant=False)

        notif_service = NotificationService(self.db)
        try:
            await notif_service.create_notification(
                user_id=target_id_val,
                title="Second-Level Appeal Assigned",
                message="An ownership claim appeal has been assigned to you for independent review.",
                notification_type=NotificationType.CLAIM_UPDATED,
                reference_type="claim",
                reference_id=claim_id_val,
            )
        except Exception as exc:
            await self.db.rollback()
            logger.warning(
                "Failed to notify reassigned appeal reviewer %s for claim %s: %s",
                target_id_val,
                claim_id_val,
                exc,
            )

        return appeal_response

    async def review_appeal(
        self,
        claim_id: uuid.UUID,
        appeal_id: uuid.UUID,
        reviewer: User,
        payload: AppealReviewRequest,
    ) -> ClaimResponse:
        """Perform independent second-level appeal adjudication ('upheld' or 'overturned')."""
        if reviewer.role not in (UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN):
            raise ForbiddenError("Only Security Officers or Administrators can review appeals.")

        decision_raw = (payload.decision or "").strip().lower()
        if decision_raw not in (AppealStatus.UPHELD.value, AppealStatus.OVERTURNED.value):
            raise ValidationError("Appeal decision must be 'upheld' or 'overturned'.")

        clean_reason = (payload.decision_reason or "").strip()
        if len(clean_reason) < 5:
            raise ValidationError("A clear decision reason of at least 5 characters is required.")

        stmt = (
            select(Claim)
            .options(*self._claim_load_options())
            .where(Claim.id == claim_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        claim = (await self.db.execute(stmt)).scalar_one_or_none()
        if not claim:
            raise NotFoundError("Claim not found.")

        if self._is_conflict_party(claim, reviewer.id):
            raise ForbiddenError("Involved parties cannot adjudicate their own claim appeal.")

        appeal = (
            await self.db.execute(
                select(ClaimAppeal)
                .where(
                    ClaimAppeal.id == appeal_id,
                    ClaimAppeal.claim_id == claim_id,
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
        if not appeal:
            raise NotFoundError("Appeal not found for this claim.")

        appeal_status_val = appeal.status.value if hasattr(appeal.status, "value") else str(appeal.status)
        if appeal_status_val not in (AppealStatus.SUBMITTED.value, AppealStatus.UNDER_REVIEW.value):
            raise ValidationError(f"Appeal has already been decided ({appeal_status_val}).")

        if claim.status != ClaimStatus.APPEALED:
            raise ValidationError(f"Claim is not currently in appealed status (current: {claim.status.value}).")

        is_original_reviewer = (
            appeal.original_reviewer_id is not None
            and str(appeal.original_reviewer_id) == str(reviewer.id)
        )
        if is_original_reviewer and reviewer.role != UserRole.SUPER_ADMIN:
            raise ForbiddenError("The original reviewer cannot review their own rejected decision on appeal.")

        if (
            reviewer.role == UserRole.SECURITY_OFFICER
            and appeal.assigned_reviewer_id is not None
            and str(appeal.assigned_reviewer_id) != str(reviewer.id)
        ):
            raise ForbiddenError("This appeal is assigned to another reviewer.")

        now = datetime.now(timezone.utc)
        old_claim_status = claim.status.value

        if decision_raw == AppealStatus.OVERTURNED.value:
            # Verify both linked reports remain eligible before overturning (never reopen closed/cancelled/expired/recovered).
            eligible_report_statuses = (
                ReportStatus.ACTIVE,
                ReportStatus.SUBMITTED,
                ReportStatus.RECOVERY_IN_PROGRESS,
            )
            if not claim.lost_report or not claim.found_report:
                raise ValidationError(
                    "Cannot overturn appeal because one or both linked reports are unavailable."
                )
            if claim.lost_report.status not in eligible_report_statuses:
                raise ValidationError(
                    f"Cannot overturn appeal because the lost report is {claim.lost_report.status.value}."
                )
            if claim.found_report.status not in eligible_report_statuses:
                raise ValidationError(
                    f"Cannot overturn appeal because the found report is {claim.found_report.status.value}."
                )

            # Ensure no other approved/resolved claim exists for either report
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
                raise ValidationError(
                    "Another claim for one of these reports is already approved or resolved."
                )

            appeal.status = AppealStatus.OVERTURNED
            claim.status = ClaimStatus.APPROVED
            claim.reviewed_at = now
            claim.lost_report.status = ReportStatus.RECOVERY_IN_PROGRESS
            claim.found_report.status = ReportStatus.RECOVERY_IN_PROGRESS

            # Restore linked AIMatch status to CLAIMED when it had been reset to PENDING on rejection
            if claim.match_id:
                m_res = await self.db.execute(select(AIMatch).where(AIMatch.id == claim.match_id))
                m_obj = m_res.scalar_one_or_none()
                if m_obj and m_obj.status == MatchStatus.PENDING:
                    m_obj.status = MatchStatus.CLAIMED

            # Unlock private conversation if absent
            conv_res = await self.db.execute(
                select(Conversation).where(Conversation.claim_id == claim.id)
            )
            if not conv_res.scalar_one_or_none():
                self.db.add(
                    Conversation(
                        claim_id=claim.id,
                        participant_1_id=claim.claimant_id,
                        participant_2_id=claim.found_report.user_id if claim.found_report else reviewer.id,
                        status=ConversationStatus.ACTIVE,
                    )
                )
            audit_action = "claim_appeal_overturned"
            notif_title = "Appeal Approved — Claim Overturned"
            notif_msg = f"Your appeal was approved on second-level review. Reason: {clean_reason}"
        else:
            appeal.status = AppealStatus.UPHELD
            claim.status = ClaimStatus.REJECTED
            claim.reviewed_at = now
            audit_action = "claim_appeal_upheld"
            notif_title = "Appeal Decision — Rejection Upheld"
            notif_msg = f"Your appeal was reviewed and the original rejection was upheld. Reason: {clean_reason}"

        appeal.decided_by_id = reviewer.id
        appeal.decision_reason = clean_reason
        if payload.decision_notes:
            appeal.decision_notes = payload.decision_notes.strip()
        appeal.decided_at = now
        if appeal.assigned_reviewer_id is None:
            appeal.assigned_reviewer_id = reviewer.id
            appeal.assigned_at = now

        await AuditService.log_action(
            db=self.db,
            user_id=reviewer.id,
            action=audit_action,
            resource_type="claim",
            resource_id=claim.id,
            old_values={"status": old_claim_status, "appeal_status": appeal_status_val},
            new_values={
                "status": claim.status.value,
                "appeal_id": str(appeal.id),
                "appeal_status": appeal.status.value,
                "exceptional_override": is_original_reviewer and reviewer.role == UserRole.SUPER_ADMIN,
            },
            reason=clean_reason,
            commit=False,
        )
        if decision_raw == AppealStatus.OVERTURNED.value:
            await AuditService.log_action(
                db=self.db,
                user_id=reviewer.id,
                action="claim_handover_unlocked",
                resource_type="claim",
                resource_id=claim.id,
                old_values={"status": old_claim_status},
                new_values={"status": ClaimStatus.APPROVED.value},
                reason="Handover workflow unlocked after appeal overturned original rejection.",
                commit=False,
            )

        claim_id_val = claim.id
        claimant_id_val = claim.claimant_id
        reviewer_id_val = reviewer.id
        reviewer_role_val = reviewer.role
        await self.db.commit()

        notif_service = NotificationService(self.db)
        try:
            await notif_service.create_notification(
                user_id=claimant_id_val,
                title=notif_title,
                message=notif_msg,
                notification_type=NotificationType.CLAIM_UPDATED,
                reference_type="claim",
                reference_id=claim_id_val,
            )
        except Exception as exc:
            await self.db.rollback()
            logger.warning(
                "Failed to send appeal decision notification for claim %s: %s",
                claim_id_val,
                exc,
            )

        return await self.get_claim_by_id(
            claim_id_val,
            current_user_id=reviewer_id_val,
            is_staff=True,
            user_role=reviewer_role_val,
        )

    # ── Verification History Timeline ─────────────────────────────────────────

    async def get_claim_history(
        self,
        claim_id: uuid.UUID,
        current_user: User,
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        """Return immutable, chronological, role-redacted verification history from AuditLog."""
        stmt = select(Claim).options(*self._claim_load_options()).where(Claim.id == claim_id)
        claim = (await self.db.execute(stmt.execution_options(populate_existing=True))).scalar_one_or_none()
        if not claim:
            raise NotFoundError("Claim not found.")

        is_claimant = str(claim.claimant_id) == str(current_user.id)
        is_finder = bool(claim.found_report and str(claim.found_report.user_id) == str(current_user.id))
        is_reviewer = self._is_authorized_reviewer(claim, current_user.id, current_user.role)

        if not (is_claimant or is_finder or is_reviewer or current_user.role == UserRole.SUPER_ADMIN):
            raise ForbiddenError("You are not authorized to view this claim's verification history.")

        effective_staff = is_reviewer
        handover_ids_res = await self.db.execute(
            select(HandoverRecord.id).where(HandoverRecord.claim_id == claim.id)
        )
        handover_ids = list(handover_ids_res.scalars().all())
        claim_filter = and_(
            AuditLog.resource_type == "claim",
            AuditLog.resource_id == claim.id,
        )
        if handover_ids:
            query = select(AuditLog).where(
                or_(
                    claim_filter,
                    and_(
                        AuditLog.resource_type == "handover",
                        AuditLog.resource_id.in_(handover_ids),
                    ),
                )
            )
        else:
            query = select(AuditLog).where(claim_filter)
        if not effective_staff and not is_claimant and is_finder:
            query = query.where(AuditLog.action.in_(_FINDER_VISIBLE_HISTORY_ACTIONS))

        total = int(
            await self.db.scalar(select(func.count()).select_from(query.subquery())) or 0
        )
        rows = list(
            (
                await self.db.execute(
                    query.order_by(AuditLog.created_at.asc(), AuditLog.id.asc())
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            ).scalars().all()
        )

        # Safe keys allowed in serialized timeline metadata (never private clues or raw evidence)
        safe_meta_keys = {
            "files_count",
            "evidence_count",
            "answers_count",
            "appeal_id",
            "appeal_status",
            "exceptional_override",
            "assigned_officer_id",
            "assigned_reviewer_id",
        }

        items: list[ClaimHistoryEntryResponse] = []
        for row in rows:
            old_vals = row.old_values if isinstance(row.old_values, dict) else {}
            new_vals = row.new_values if isinstance(row.new_values, dict) else {}

            actor_user = getattr(row, "user", None)
            if row.user_id is None:
                actor_label = "System"
            elif str(row.user_id) == str(current_user.id):
                actor_label = "You"
            elif effective_staff and actor_user is not None:
                role_val = actor_user.role.value if hasattr(actor_user.role, "value") else str(actor_user.role)
                name = f"{actor_user.first_name} {actor_user.last_name}".strip()
                actor_label = f"{name} ({role_val})" if name else role_val
            elif actor_user is not None:
                role_val = actor_user.role.value if hasattr(actor_user.role, "value") else str(actor_user.role)
                if role_val == UserRole.SUPER_ADMIN.value:
                    actor_label = "Administrator"
                elif role_val == UserRole.SECURITY_OFFICER.value:
                    actor_label = "Security Officer"
                else:
                    actor_label = "Claimant"
            else:
                actor_label = "System"

            metadata: dict | None = None
            if effective_staff:
                filtered = {k: v for k, v in new_vals.items() if k in safe_meta_keys and v is not None}
                metadata = filtered or None
            elif is_claimant:
                claimant_keys = {"files_count", "evidence_count", "answers_count", "appeal_status"}
                filtered = {k: v for k, v in new_vals.items() if k in claimant_keys and v is not None}
                metadata = filtered or None

            reason: str | None = None
            if effective_staff:
                reason = row.reason
            elif is_claimant and row.action in (
                "claim_rejected",
                "claim_more_evidence_requested",
                "claim_appeal_submitted",
                "claim_appeal_upheld",
                "claim_appeal_overturned",
            ):
                reason = row.reason

            items.append(
                ClaimHistoryEntryResponse(
                    id=row.id,
                    action=row.action,
                    label=_HISTORY_LABELS.get(row.action, row.action.replace("_", " ").title()),
                    actor_label=actor_label,
                    actor_id=row.user_id if effective_staff else None,
                    old_status=old_vals.get("status"),
                    new_status=new_vals.get("status"),
                    reason=reason,
                    metadata=metadata,
                    created_at=row.created_at,
                )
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
