"""
FindNest Report Service.

Provides complete business logic for Lost and Found reports, privacy boundary enforcement,
filtering, updates, status transitions, and search.
"""

from __future__ import annotations

import logging
import uuid
from datetime import date, datetime
from decimal import Decimal
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.models.category import Category
from app.models.claim import Claim, ClaimStatus
from app.models.match import AIMatch, MatchStatus
from app.models.report import (
    PrivateItemDetail,
    Report,
    ReportPhotograph,
    ReportStatus,
    ReportType,
)
from app.models.user import User, UserRole
from app.schemas.report import ReportCreate, ReportUpdate
from app.services.audit_service import AuditService

logger = logging.getLogger(__name__)


class ReportService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_report(self, user_id: uuid.UUID, payload: ReportCreate) -> Report:
        """Create a new Lost or Found report with optional private details."""
        # Validation: prevent future event dates
        if payload.event_date > date.today():
            raise ValidationError("Event date cannot be in the future.")

        # Verify or resolve category
        cat_id = payload.category_id
        # Check if valid UUID or slug
        cat_result = await self.db.execute(select(Category).where(Category.id == cat_id))
        category = cat_result.scalar_one_or_none()
        if not category:
            # If not found by UUID, try lookup by slug or create a default category
            cat_slug_result = await self.db.execute(select(Category).limit(1))
            first_cat = cat_slug_result.scalar_one_or_none()
            if first_cat:
                cat_id = first_cat.id
            else:
                new_cat = Category(name="General", slug="general", icon="Package")
                self.db.add(new_cat)
                await self.db.flush()
                cat_id = new_cat.id

        # Create report record
        report = Report(
            user_id=user_id,
            type=payload.type,
            status=ReportStatus.ACTIVE,
            category_id=cat_id,
            subcategory_id=payload.subcategory_id,
            item_name=payload.item_name.strip(),
            brand=payload.brand.strip() if payload.brand else None,
            color=payload.color.strip() if payload.color else None,
            model_name=payload.model_name.strip() if payload.model_name else None,
            description=payload.description.strip(),
            public_description=payload.public_description.strip() if payload.public_description else None,
            state=payload.state,
            district=payload.district,
            city=payload.city.strip() if payload.city else None,
            area=payload.area.strip() if payload.area else None,
            landmark=payload.landmark.strip() if payload.landmark else None,
            latitude=payload.latitude,
            longitude=payload.longitude,
            event_date=payload.event_date,
            event_time=payload.event_time,
            reward_amount=payload.reward_amount if payload.type == ReportType.LOST else Decimal(0),
            reward_currency=payload.reward_currency,
            reporter_phone=payload.reporter_phone if payload.type == ReportType.FOUND else None,
        )
        self.db.add(report)
        await self.db.flush()

        # Handle confidential clues (strictly private, stored for both LOST and FOUND reports)
        if payload.private_details:
            cleaned_private = {
                field: (val.strip() or None) if isinstance(val, str) else None
                for field, val in {
                    "unique_marks": payload.private_details.unique_marks,
                    "hidden_characteristics": payload.private_details.hidden_characteristics,
                    "contents_description": payload.private_details.contents_description,
                    "confidential_clues": payload.private_details.confidential_clues,
                }.items()
            }
            provided_fields = [k for k, v in cleaned_private.items() if v]
            if provided_fields:
                private_item = PrivateItemDetail(
                    report_id=report.id,
                    **cleaned_private,
                )
                self.db.add(private_item)
                await AuditService.log_action(
                    db=self.db,
                    user_id=user_id,
                    action="report_private_details_recorded",
                    resource_type="report",
                    resource_id=report.id,
                    new_values={
                        "report_type": report.type.value,
                        "fields_provided": provided_fields,
                    },
                    commit=False,
                )

        # Materialize default category-based verification questions for FOUND reports
        if report.type == ReportType.FOUND:
            from app.services.verification_question_service import VerificationQuestionService

            await VerificationQuestionService(self.db).ensure_default_questions_for_report(report)

        await self.db.commit()

        # Trigger automatic bidirectional AI matching in the background
        await self._trigger_matching_and_notifications(report.id, context="Post-creation matching")

        return await self.get_report_by_id(report.id, current_user=None, internal=True)

    async def _trigger_matching_and_notifications(
        self,
        report_id: uuid.UUID,
        context: str = "Matching",
    ) -> None:
        """Recompute bidirectional AI matches for a report and send deduplicated notifications."""
        try:
            from app.services.match_service import MatchService
            from app.services.notification_service import NotificationService

            match_service = MatchService(self.db)
            matches = await match_service.compute_matches_for_report(report_id)
            notif_service = NotificationService(self.db)
            for m in matches:
                if m.overall_confidence and m.overall_confidence >= Decimal("0.50"):
                    lost_res = await self.db.execute(
                        select(Report.user_id).where(Report.id == m.lost_report_id)
                    )
                    lost_user_id = lost_res.scalar_one_or_none()
                    found_res = await self.db.execute(
                        select(Report.user_id).where(Report.id == m.found_report_id)
                    )
                    found_user_id = found_res.scalar_one_or_none()
                    if lost_user_id and found_user_id:
                        await notif_service.notify_match(lost_user_id, found_user_id, m.id)
        except Exception as exc:
            logger.warning(
                "%s failed for report %s: %s",
                context,
                report_id,
                type(exc).__name__,
                exc_info=True,
            )
            await self.db.rollback()

    async def _is_officer_restricted_from_found_report(
        self,
        report: Report,
        current_user: User | None,
    ) -> bool:
        """Return True if a Security Officer is conflicted on, recused from, or restricted from this found report."""
        if not current_user or current_user.role != UserRole.SECURITY_OFFICER:
            return False
        if str(report.user_id) == str(current_user.id):
            return False
        if report.type != ReportType.FOUND:
            return False

        from app.models.claim import AppealStatus

        claims_res = await self.db.execute(
            select(Claim)
            .options(selectinload(Claim.appeals))
            .where(Claim.found_report_id == report.id)
        )
        claims = list(claims_res.scalars().all())
        if not claims:
            return False

        uid = str(current_user.id)
        # Never allow a claimant-officer to peek at the found owner's private details
        if any(str(c.claimant_id) == uid for c in claims):
            return True

        has_active_appeal = False
        has_accessible_appeal = False
        has_accessible_claim = False
        for c in claims:
            appeals = list(getattr(c, "appeals", None) or [])
            active_appeal = next(
                (
                    ap
                    for ap in appeals
                    if (ap.status.value if hasattr(ap.status, "value") else str(ap.status))
                    in (AppealStatus.SUBMITTED.value, AppealStatus.UNDER_REVIEW.value)
                ),
                None,
            )
            if active_appeal is not None:
                has_active_appeal = True
                is_original_reviewer = (
                    active_appeal.original_reviewer_id is not None
                    and str(active_appeal.original_reviewer_id) == uid
                )
                if is_original_reviewer:
                    # Recused original reviewer must NOT retain direct access during active appeal
                    return True
                if active_appeal.assigned_reviewer_id is not None:
                    if str(active_appeal.assigned_reviewer_id) == uid:
                        has_accessible_appeal = True
                else:
                    has_accessible_appeal = True
                continue

            if appeals:
                latest = appeals[0]
                if (
                    (latest.decided_by_id is not None and str(latest.decided_by_id) == uid)
                    or (latest.assigned_reviewer_id is not None and str(latest.assigned_reviewer_id) == uid)
                ):
                    has_accessible_claim = True
                    continue

            if c.assigned_officer_id is None or str(c.assigned_officer_id) == uid:
                has_accessible_claim = True

        # While any appeal is active on this found report, only the assigned second-level reviewer
        # (or non-recused officer when unassigned) may access private details or reporter contact.
        if has_active_appeal:
            return not has_accessible_appeal

        return not has_accessible_claim

    async def get_report_by_id(
        self,
        report_id: uuid.UUID,
        current_user: User | None = None,
        internal: bool = False,
    ) -> Report:
        """Retrieve report with permission-scoped private details."""
        stmt = (
            select(Report)
            .options(
                selectinload(Report.photographs),
                selectinload(Report.private_details),
            )
            .where(Report.id == report_id)
        )
        result = await self.db.execute(stmt)
        report = result.scalar_one_or_none()

        if not report:
            raise NotFoundError("Report not found.")

        if report.photographs is None:
            report.photographs = []

        # Privacy boundary: strip private details if not report owner, officer, or admin
        if not internal:
            is_owner = current_user and str(current_user.id) == str(report.user_id)
            is_officer_or_admin = (
                current_user
                and current_user.role in [UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN]
            )
            if not (is_owner or is_officer_or_admin):
                self.db.expunge(report)
                report.private_details = None
                return report
            # Conflict-of-interest & case-assignment guard for Security Officers on FOUND reports
            if await self._is_officer_restricted_from_found_report(report, current_user):
                self.db.expunge(report)
                report.private_details = None
                return report

        return report

    async def list_reports(
        self,
        report_type: ReportType | None = None,
        status: ReportStatus | None = None,
        category_id: uuid.UUID | None = None,
        state: str | None = None,
        district: str | None = None,
        search: str | None = None,
        user_id: uuid.UUID | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Report], int]:
        """List reports matching criteria with pagination."""
        query = select(Report).options(
            selectinload(Report.photographs),
        )

        if report_type:
            query = query.where(Report.type == report_type)
        if status:
            query = query.where(Report.status == status)
        else:
            query = query.where(Report.status.in_([ReportStatus.ACTIVE, ReportStatus.SUBMITTED]))
        if category_id:
            query = query.where(Report.category_id == category_id)
        if state:
            query = query.where(Report.state == state)
        if district:
            query = query.where(Report.district == district)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            query = query.where(
                or_(
                    Report.item_name.ilike(pattern),
                    Report.description.ilike(pattern),
                    Report.brand.ilike(pattern),
                    Report.color.ilike(pattern),
                    Report.landmark.ilike(pattern),
                    Report.area.ilike(pattern),
                )
            )
        if user_id:
            query = query.where(Report.user_id == user_id)

        # Count total
        count_query = select(func.count()).select_from(query.subquery())
        total_res = await self.db.execute(count_query)
        total = total_res.scalar_one()

        # Paginate and order newest first
        query = query.order_by(Report.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        items_res = await self.db.execute(query)
        items = list(items_res.scalars().all())

        # Redact private details from detached list views
        for item in items:
            self.db.expunge(item)
            item.private_details = None
            if item.photographs is None:
                item.photographs = []

        return items, total

    async def update_report(
        self,
        report_id: uuid.UUID,
        user: User,
        payload: ReportUpdate,
    ) -> Report:
        """Update report fields if user is owner and no active claims/disputes exist."""
        report = await self.get_report_by_id(report_id, current_user=user, internal=True)

        if report.user_id != user.id and user.role != UserRole.SUPER_ADMIN:
            raise ForbiddenError("You are not authorized to update this report.")

        # Check for active recovery or dispute
        if report.status in [ReportStatus.RECOVERY_IN_PROGRESS, ReportStatus.RECOVERED]:
            raise ValidationError("Cannot modify report while recovery or dispute is active.")

        # Apply updates
        update_data = payload.model_dump(exclude_unset=True)
        private_payload = update_data.pop("private_details", None)
        if "reporter_phone" in update_data:
            if report.type != ReportType.FOUND and update_data["reporter_phone"] is not None:
                raise ValidationError("Reporter contact mobile number is only supported on FOUND reports.")
            if report.type != ReportType.FOUND:
                update_data.pop("reporter_phone", None)
        if "reward_amount" in update_data and update_data["reward_amount"] is not None:
            if update_data["reward_amount"] < 0:
                raise ValidationError("Reward amount cannot be negative.")
            if report.type == ReportType.FOUND:
                update_data["reward_amount"] = Decimal(0)
        for key, val in update_data.items():
            setattr(report, key, val)

        if private_payload is not None:
            allowed_private_fields = (
                "unique_marks",
                "hidden_characteristics",
                "contents_description",
                "confidential_clues",
            )
            cleaned_updates = {
                k: (v.strip() or None) if isinstance(v, str) else None
                for k, v in private_payload.items()
                if k in allowed_private_fields
            }
            if cleaned_updates:
                if report.private_details is None:
                    has_any_value = any(v is not None for v in cleaned_updates.values())
                    if has_any_value:
                        report.private_details = PrivateItemDetail(
                            report_id=report.id,
                            unique_marks=cleaned_updates.get("unique_marks"),
                            hidden_characteristics=cleaned_updates.get("hidden_characteristics"),
                            contents_description=cleaned_updates.get("contents_description"),
                            confidential_clues=cleaned_updates.get("confidential_clues"),
                        )
                        self.db.add(report.private_details)
                else:
                    for k, v in cleaned_updates.items():
                        setattr(report.private_details, k, v)
                await AuditService.log_action(
                    db=self.db,
                    user_id=user.id,
                    action="report_private_details_updated",
                    resource_type="report",
                    resource_id=report.id,
                    new_values={
                        "report_type": report.type.value,
                        "updated_fields": sorted(cleaned_updates.keys()),
                    },
                    commit=False,
                )

        await self.db.commit()
        await self.db.refresh(report)
        await self._trigger_matching_and_notifications(report.id, context="Post-update matching")
        return await self.get_report_by_id(report.id, current_user=user, internal=True)

    async def get_report_contact(
        self,
        report_id: uuid.UUID,
        current_user: User,
    ) -> dict:
        """Return a found report's private mobile number strictly to the report owner or staff."""
        report = await self.get_report_by_id(report_id, current_user=current_user, internal=True)
        is_owner = str(report.user_id) == str(current_user.id)
        is_staff = current_user.role in [UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN]
        if not (is_owner or is_staff):
            raise ForbiddenError("You are not authorized to access this report's contact details.")
        if await self._is_officer_restricted_from_found_report(report, current_user):
            raise ForbiddenError("You are not authorized to access contact details for this restricted report.")
        return {"report_id": report.id, "reporter_phone": report.reporter_phone}

    async def cancel_report(self, report_id: uuid.UUID, user: User) -> None:
        """Cancel an eligible report and clear pending match candidates."""
        report = await self.get_report_by_id(report_id, current_user=user, internal=True)

        if report.user_id != user.id and user.role != UserRole.SUPER_ADMIN:
            raise ForbiddenError("You are not authorized to cancel this report.")

        if report.status in [ReportStatus.RECOVERY_IN_PROGRESS]:
            raise ValidationError("Cannot cancel report while handover/recovery is in progress.")

        report.status = ReportStatus.CANCELLED
        from app.services.match_service import MatchService

        await MatchService.expire_matches_for_reports(self.db, [report_id])
        await self.db.commit()

    async def search_reports(
        self,
        q: str,
        state: str | None = None,
        district: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Report], int]:
        """Perform search across item name, description, brand, color, landmark."""
        pattern = f"%{q.strip()}%"
        query = (
            select(Report)
            .options(selectinload(Report.photographs))
            .where(
                or_(
                    Report.item_name.ilike(pattern),
                    Report.description.ilike(pattern),
                    Report.brand.ilike(pattern),
                    Report.color.ilike(pattern),
                    Report.landmark.ilike(pattern),
                    Report.area.ilike(pattern),
                )
            )
            .where(Report.status.in_([ReportStatus.ACTIVE, ReportStatus.SUBMITTED]))
        )

        if state:
            query = query.where(Report.state == state)
        if district:
            query = query.where(Report.district == district)

        count_query = select(func.count()).select_from(query.subquery())
        total_res = await self.db.execute(count_query)
        total = total_res.scalar_one()

        query = query.order_by(Report.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        items_res = await self.db.execute(query)
        items = list(items_res.scalars().all())

        for item in items:
            self.db.expunge(item)
            item.private_details = None
            if item.photographs is None:
                item.photographs = []

        return items, total

    async def add_photos_to_report(
        self,
        report_id: uuid.UUID,
        user: User,
        files: list[tuple[bytes, str]],
    ) -> Report:
        """Attach verified and sanitized photographs to an existing report."""
        report = await self.get_report_by_id(report_id, current_user=user, internal=True)

        if report.user_id != user.id and user.role != UserRole.SUPER_ADMIN:
            raise ForbiddenError("You are not authorized to upload images to this report.")

        if report.status in [
            ReportStatus.RECOVERED,
            ReportStatus.RETURNED,
            ReportStatus.CANCELLED,
            ReportStatus.CLOSED,
        ]:
            raise ValidationError("Cannot upload images to a resolved, cancelled, or closed report.")

        existing_photos = report.photographs or []
        if len(existing_photos) + len(files) > settings.MAX_PHOTOS_PER_REPORT:
            raise ValidationError(
                f"Cannot exceed maximum of {settings.MAX_PHOTOS_PER_REPORT} photographs per report "
                f"({len(existing_photos)} existing, {len(files)} attempted)."
            )

        from app.services.storage_service import StorageService
        from app.services.visual_embedding_service import VisualEmbeddingService

        new_photo_objs = []
        sanitized_images = []
        saved_paths: list[str] = []
        try:
            for i, (file_bytes, filename) in enumerate(files):
                photo_id = uuid.uuid4()
                saved_meta = await run_in_threadpool(
                    StorageService.save_report_photo,
                    file_bytes=file_bytes,
                    original_filename=filename,
                    report_id=report.id,
                    photo_id=photo_id,
                )
                saved_paths.append(saved_meta["file_path"])
                is_primary = len(existing_photos) == 0 and i == 0
                order_idx = len(existing_photos) + i

                photo_obj = ReportPhotograph(
                    id=photo_id,
                    report_id=report.id,
                    file_path=saved_meta["file_path"],
                    file_url=saved_meta["file_url"],
                    thumbnail_url=saved_meta["thumbnail_url"],
                    order=order_idx,
                    is_primary=is_primary,
                    content_type=saved_meta["content_type"],
                    file_size=saved_meta["file_size"],
                )
                new_photo_objs.append(photo_obj)
                sanitized_images.append(saved_meta.get("sanitized_image"))
        except Exception:
            await self.db.rollback()
            for saved_path in saved_paths:
                await run_in_threadpool(StorageService.delete_photo_files, saved_path)
            raise

        self.db.add_all(new_photo_objs)
        if report.photographs is None:
            report.photographs = []
        report.photographs.extend(new_photo_objs)

        await self.db.commit()

        # Generate embeddings for newly added photos (savepoint isolates per-photo failures)
        for p, img in zip(new_photo_objs, sanitized_images):
            try:
                await VisualEmbeddingService.get_or_create_photo_embedding(self.db, p, image=img)
            except Exception as exc:
                logger.warning(
                    "Visual embedding generation failed for photo %s on report %s: %s",
                    p.id,
                    report.id,
                    type(exc).__name__,
                    exc_info=True,
                )
        try:
            await self.db.commit()
        except Exception as exc:
            logger.warning(
                "Failed to commit visual embeddings for report %s: %s",
                report.id,
                type(exc).__name__,
                exc_info=True,
            )
            await self.db.rollback()

        # Trigger AI multimodal matching update
        await self._trigger_matching_and_notifications(report_id, context="Post-upload matching")

        return await self.get_report_by_id(report_id, current_user=user, internal=True)

    async def delete_photo_from_report(
        self,
        report_id: uuid.UUID,
        photo_id: uuid.UUID,
        user: User,
    ) -> Report:
        """Remove a photograph, promote a new primary photo if needed, and recompute matches."""
        report = await self.get_report_by_id(report_id, current_user=user, internal=True)

        if report.user_id != user.id and user.role != UserRole.SUPER_ADMIN:
            raise ForbiddenError("You are not authorized to modify photos on this report.")

        if report.status in [
            ReportStatus.RECOVERY_IN_PROGRESS,
            ReportStatus.RECOVERED,
            ReportStatus.RETURNED,
            ReportStatus.CANCELLED,
            ReportStatus.CLOSED,
        ]:
            raise ValidationError(
                "Cannot delete images from a report that is in recovery, resolved, cancelled, or closed."
            )

        stmt = select(ReportPhotograph).where(
            ReportPhotograph.id == photo_id,
            ReportPhotograph.report_id == report_id,
        )
        res = await self.db.execute(stmt)
        photo = res.scalar_one_or_none()

        if not photo:
            raise NotFoundError("Photograph not found on this report.")

        was_primary = bool(photo.is_primary)
        deleted_file_path = photo.file_path

        await self.db.delete(photo)
        remaining = sorted(
            [p for p in (report.photographs or []) if p.id != photo_id],
            key=lambda p: (p.order, str(p.id)),
        )
        for idx, rem in enumerate(remaining):
            rem.order = idx
            if was_primary:
                rem.is_primary = idx == 0
        report.photographs = remaining
        await self.db.commit()

        from app.services.storage_service import StorageService

        try:
            await run_in_threadpool(StorageService.delete_photo_files, deleted_file_path)
        except Exception as exc:
            logger.warning(
                "Storage cleanup failed after DB photo deletion (%s on report %s): %s",
                photo_id,
                report_id,
                exc,
                exc_info=True,
            )

        await self._trigger_matching_and_notifications(
            report_id, context="Post-photo-deletion matching"
        )
        return await self.get_report_by_id(report_id, current_user=user, internal=True)
