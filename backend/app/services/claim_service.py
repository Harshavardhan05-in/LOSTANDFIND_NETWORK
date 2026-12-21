"""
FindNest Claim Verification Service.

Manages ownership claim submissions, claimant evidence, verification Q&A,
Security Officer evaluation workflows, appeals, and handover unlocks.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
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
from app.schemas.claim import (
    ClaimCreate,
    ClaimEvidenceCreate,
    ClaimEvidenceResponse,
    ClaimReportSummary,
    ClaimResponse,
    ClaimUpdate,
    ReporterContactResponse,
    VerificationAnswerCreate,
    VerificationAnswerResponse,
)
from app.schemas.report import PrivateItemDetailResponse, ReportPhotoResponse
from app.services.audit_service import AuditService
from app.services.storage_service import StorageService


class ClaimService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def _claim_load_options(self):
        return (
            selectinload(Claim.evidence),
            selectinload(Claim.answers),
            selectinload(Claim.lost_report).selectinload(Report.private_details),
            selectinload(Claim.lost_report).selectinload(Report.photographs),
            selectinload(Claim.found_report).selectinload(Report.private_details),
            selectinload(Claim.found_report).selectinload(Report.photographs),
            selectinload(Claim.found_report).selectinload(Report.user),
        )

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
        """Return True only when user is an authorized, non-conflicted reviewer for this claim."""
        if user_role not in (UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN):
            return False
        if cls._is_conflict_party(claim, user_id):
            return False
        if user_role == UserRole.SUPER_ADMIN:
            return True
        return claim.assigned_officer_id is None or str(claim.assigned_officer_id) == str(user_id)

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
            [VerificationAnswerResponse.model_validate(a) for a in (claim.answers or [])]
            if can_view_evidence
            else []
        )

        return ClaimResponse(
            id=claim.id,
            lost_report_id=claim.lost_report_id,
            found_report_id=claim.found_report_id,
            claimant_id=claim.claimant_id,
            match_id=claim.match_id,
            status=claim.status,
            assigned_officer_id=claim.assigned_officer_id,
            officer_notes=claim.officer_notes,
            admin_notes=claim.admin_notes,
            rejection_reason=claim.rejection_reason,
            is_suspicious=claim.is_suspicious,
            submitted_at=claim.submitted_at,
            reviewed_at=claim.reviewed_at,
            resolved_at=claim.resolved_at,
            item_title=item_title,
            handover_code=handover_code,
            evidence=ev_list,
            answers=ans_list,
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

        # Validate verification answer question IDs belong to the found report
        if payload.answers:
            q_ids = {ans.question_id for ans in payload.answers}
            q_res = await self.db.execute(
                select(VerificationQuestion.id).where(
                    VerificationQuestion.id.in_(q_ids),
                    VerificationQuestion.report_id == payload.found_report_id,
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

        # Add evidence line items (ignore client-supplied file_path to prevent arbitrary path injection)
        for ev in payload.evidence:
            evidence_item = ClaimEvidence(
                claim_id=claim.id,
                evidence_type=ev.evidence_type,
                file_path=None,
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

        await AuditService.log_action(
            db=self.db,
            user_id=claimant_id,
            action="claim_submitted",
            resource_type="claim",
            resource_id=claim.id,
            new_values={
                "lost_report_id": str(payload.lost_report_id),
                "found_report_id": str(payload.found_report_id),
                "evidence_count": len(payload.evidence),
                "answers_count": len(payload.answers),
            },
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

        if answers:
            q_ids = {ans.question_id for ans in answers}
            q_res = await self.db.execute(
                select(VerificationQuestion.id).where(
                    VerificationQuestion.id.in_(q_ids),
                    VerificationQuestion.report_id == found_report_id,
                )
            )
            if set(q_res.scalars().all()) != q_ids:
                raise ValidationError("One or more verification questions do not belong to the found report.")

        claim = Claim(
            lost_report_id=lost_report_id,
            found_report_id=found_report_id,
            claimant_id=claimant_id,
            match_id=match_id,
            status=ClaimStatus.PENDING,
        )
        self.db.add(claim)
        await self.db.flush()

        for file_bytes, filename in uploaded_files:
            ev_id = uuid.uuid4()
            stored = await run_in_threadpool(
                StorageService.save_private_evidence,
                file_bytes,
                filename,
                claim.id,
                ev_id,
            )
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
                "lost_report_id": str(lost_report_id),
                "found_report_id": str(found_report_id),
                "files_count": len(uploaded_files),
                "answers_count": len(answers),
            },
            commit=False,
        )
        await self.db.commit()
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

        if answers:
            q_ids = {ans.question_id for ans in answers}
            q_res = await self.db.execute(
                select(VerificationQuestion.id).where(
                    VerificationQuestion.id.in_(q_ids),
                    VerificationQuestion.report_id == claim.found_report_id,
                )
            )
            if set(q_res.scalars().all()) != q_ids:
                raise ValidationError("One or more verification questions do not belong to the found report.")

        for file_bytes, filename in uploaded_files:
            ev_id = uuid.uuid4()
            stored = await run_in_threadpool(
                StorageService.save_private_evidence,
                file_bytes,
                filename,
                claim.id,
                ev_id,
            )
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
            query = query.outerjoin(Report, Claim.found_report_id == Report.id).where(
                or_(
                    Claim.assigned_officer_id == user_id,
                    Claim.assigned_officer_id.is_(None),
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

        action_map = {
            ClaimStatus.APPROVED: "claim_approved",
            ClaimStatus.REJECTED: "claim_rejected",
            ClaimStatus.MORE_EVIDENCE_REQUIRED: "claim_more_evidence_requested",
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
            reason=payload.rejection_reason or payload.officer_notes,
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
