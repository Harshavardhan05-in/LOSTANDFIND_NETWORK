"""
FindNest Match Service.

Coordinates bidirectional matching workflows, duplicate match prevention,
idempotent score updates, evidence persistence, and notification triggers.
"""

from __future__ import annotations

import time
import uuid
from decimal import Decimal
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.match import AIMatch, MatchEvidence, MatchStatus
from app.models.report import Report, ReportStatus, ReportType
from app.models.user import User, UserRole
from app.services.ai_service import AIService
from app.services.visual_embedding_service import VisualEmbeddingService


class MatchService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def compute_matches_for_report(self, report_id: uuid.UUID) -> list[AIMatch]:
        """Trigger bidirectional matching against eligible opposite reports."""
        start_time = time.time()

        # 1. Fetch current target report
        stmt = (
            select(Report)
            .options(
                selectinload(Report.photographs),
                selectinload(Report.private_details),
            )
            .where(Report.id == report_id)
        )
        res = await self.db.execute(stmt)
        target_report = res.scalar_one_or_none()

        if not target_report or target_report.status not in [ReportStatus.ACTIVE, ReportStatus.SUBMITTED]:
            return []

        # 2. Identify opposite report category
        opposite_type = (
            ReportType.FOUND if target_report.type == ReportType.LOST else ReportType.LOST
        )

        # 3. Query candidate opposite reports
        candidate_stmt = (
            select(Report)
            .options(
                selectinload(Report.photographs),
                selectinload(Report.private_details),
            )
            .where(Report.type == opposite_type)
            .where(Report.status.in_([ReportStatus.ACTIVE, ReportStatus.SUBMITTED]))
        )
        candidates_res = await self.db.execute(candidate_stmt)
        candidates = list(candidates_res.scalars().all())

        created_or_updated_matches = []
        min_threshold = Decimal(str(settings.AI_MIN_CONFIDENCE))

        for cand in candidates:
            # Assign lost and found roles correctly
            if target_report.type == ReportType.LOST:
                lost_rep = target_report
                found_rep = cand
            else:
                lost_rep = cand
                found_rep = target_report

            # Prevent matching items from the exact same user
            if lost_rep.user_id == found_rep.user_id:
                continue

            # Compute visual embedding similarity across photo pairs if photos exist
            img_sim, img_evidence = await VisualEmbeddingService.compute_reports_visual_similarity(
                self.db,
                lost_rep.photographs or [],
                found_rep.photographs or [],
            )

            # Compute multimodal similarity
            match_data = AIService.compute_combined_match(
                lost_report=lost_rep,
                found_report=found_rep,
                image_similarity=img_sim,
                image_evidence=img_evidence,
            )

            confidence = match_data["overall_confidence"]
            # Record match if above minimal candidate threshold (e.g., 0.40 to retain evidence)
            if confidence >= Decimal("0.40"):
                elapsed_ms = int((time.time() - start_time) * 1000)

                # Check if match record already exists (idempotency & duplicate prevention)
                existing_stmt = select(AIMatch).where(
                    AIMatch.lost_report_id == lost_rep.id,
                    AIMatch.found_report_id == found_rep.id,
                )
                existing_res = await self.db.execute(existing_stmt)
                match_record = existing_res.scalar_one_or_none()

                if match_record:
                    # Update existing match
                    match_record.overall_confidence = confidence
                    match_record.image_similarity = match_data["image_similarity"]
                    match_record.text_similarity = match_data["text_similarity"]
                    match_record.location_similarity = match_data["location_similarity"]
                    match_record.time_similarity = match_data["time_similarity"]
                    match_record.processing_time_ms = elapsed_ms
                    match_record.model_version = match_data["model_version"]

                    # Remove old evidence entries to prevent duplicates
                    await self.db.execute(
                        delete(MatchEvidence).where(MatchEvidence.match_id == match_record.id)
                    )
                else:
                    # Create new match record
                    match_record = AIMatch(
                        lost_report_id=lost_rep.id,
                        found_report_id=found_rep.id,
                        overall_confidence=confidence,
                        image_similarity=match_data["image_similarity"],
                        text_similarity=match_data["text_similarity"],
                        location_similarity=match_data["location_similarity"],
                        time_similarity=match_data["time_similarity"],
                        status=MatchStatus.PENDING,
                        processing_time_ms=elapsed_ms,
                        model_version=match_data["model_version"],
                    )
                    self.db.add(match_record)
                    await self.db.flush()

                # Add match evidence items
                for ev in match_data["evidence"]:
                    evidence_entry = MatchEvidence(
                        match_id=match_record.id,
                        evidence_type=ev["type"],
                        description=ev["description"],
                        score=ev["score"],
                    )
                    self.db.add(evidence_entry)

                created_or_updated_matches.append(match_record)

        await self.db.commit()
        return created_or_updated_matches

    async def list_matches(
        self,
        user: User,
        report_id: uuid.UUID | None = None,
        min_confidence: float = 0.60,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[AIMatch], int]:
        """List relevant matches for user reports."""
        query = (
            select(AIMatch)
            .join(Report, or_(AIMatch.lost_report_id == Report.id, AIMatch.found_report_id == Report.id))
            .options(
                selectinload(AIMatch.evidence),
                selectinload(AIMatch.lost_report),
                selectinload(AIMatch.found_report),
            )
            .where(AIMatch.overall_confidence >= Decimal(str(min_confidence)))
            .where(AIMatch.status != MatchStatus.DISMISSED)
        )

        if report_id:
            query = query.where(
                or_(AIMatch.lost_report_id == report_id, AIMatch.found_report_id == report_id)
            )
        else:
            # Filter to reports belonging to this user (Super Admin can view system-wide matches)
            if user.role != UserRole.SUPER_ADMIN:
                query = query.where(Report.user_id == user.id)

        # Count total
        count_query = select(func.count()).select_from(query.distinct().subquery())
        total_res = await self.db.execute(count_query)
        total = total_res.scalar_one()

        query = (
            query.distinct()
            .order_by(AIMatch.overall_confidence.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items_res = await self.db.execute(query)
        items = list(items_res.scalars().all())

        return items, total

    async def dismiss_match(self, match_id: uuid.UUID, user: User) -> None:
        """Dismiss a match recommendation."""
        stmt = (
            select(AIMatch)
            .join(Report, or_(AIMatch.lost_report_id == Report.id, AIMatch.found_report_id == Report.id))
            .where(AIMatch.id == match_id)
            .where(Report.user_id == user.id)
        )
        res = await self.db.execute(stmt)
        match_obj = res.scalar_one_or_none()

        if not match_obj:
            raise NotFoundError("Match not found or unauthorized.")

        match_obj.status = MatchStatus.DISMISSED
        await self.db.commit()
