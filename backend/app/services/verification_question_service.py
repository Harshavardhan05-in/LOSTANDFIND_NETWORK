"""
FindNest Category-Based Verification Question Service.

Provides reusable, category/subcategory-aware verification question templates
(with zero expected answers stored or exposed) and owner-managed custom questions
persisted in the existing VerificationQuestion table.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.models.category import Category
from app.models.claim import Claim, ClaimStatus, VerificationQuestion
from app.models.report import Report, ReportStatus, ReportType
from app.models.user import User, UserRole
from app.services.audit_service import AuditService


@dataclass(frozen=True)
class QuestionTemplate:
    key: str
    category_key: str
    question_text: str
    display_order: int


# Reusable category-aware question templates (never contain expected answers).
CATEGORY_QUESTION_TEMPLATES: dict[str, list[QuestionTemplate]] = {
    "electronics": [
        QuestionTemplate(
            key="electronics_lockscreen_or_wallpaper",
            category_key="electronics",
            question_text="Describe the lock screen, wallpaper, or visible screen theme on the device.",
            display_order=10,
        ),
        QuestionTemplate(
            key="electronics_serial_or_imei",
            category_key="electronics",
            question_text="Provide the last 4 digits of the serial number, IMEI, or model sticker if known.",
            display_order=20,
        ),
        QuestionTemplate(
            key="electronics_marks_or_case",
            category_key="electronics",
            question_text="Describe any specific scratches, stickers, engravings, or case details.",
            display_order=30,
        ),
    ],
    "bags": [
        QuestionTemplate(
            key="bags_interior_contents",
            category_key="bags",
            question_text="List at least two specific items that were inside the bag or its pockets.",
            display_order=10,
        ),
        QuestionTemplate(
            key="bags_unique_marks",
            category_key="bags",
            question_text="Describe any hidden marks, tags, keychain attachments, or wear inside the bag.",
            display_order=20,
        ),
        QuestionTemplate(
            key="bags_compartment_detail",
            category_key="bags",
            question_text="Which pocket or compartment held the most distinctive item?",
            display_order=30,
        ),
    ],
    "wallets": [
        QuestionTemplate(
            key="wallets_cards_or_ids",
            category_key="wallets",
            question_text="Name the banks, transit cards, or IDs inside (last 4 digits only if applicable).",
            display_order=10,
        ),
        QuestionTemplate(
            key="wallets_interior_details",
            category_key="wallets",
            question_text="Describe any photos, notes, receipts, or distinctive marks inside the wallet.",
            display_order=20,
        ),
    ],
    "documents": [
        QuestionTemplate(
            key="documents_issuing_authority",
            category_key="documents",
            question_text="Which issuing authority, university, or organization issued the document?",
            display_order=10,
        ),
        QuestionTemplate(
            key="documents_partial_identifier",
            category_key="documents",
            question_text="Provide the last 3 to 4 characters of the document or ID number (do not share full ID).",
            display_order=20,
        ),
        QuestionTemplate(
            key="documents_sleeve_or_folder",
            category_key="documents",
            question_text="Describe the sleeve, envelope, folder, or other papers kept with it.",
            display_order=30,
        ),
    ],
    "jewellery": [
        QuestionTemplate(
            key="jewellery_engraving_or_clasp",
            category_key="jewellery",
            question_text="Describe any engraving, hallmark, clasp style, or inner inscription.",
            display_order=10,
        ),
        QuestionTemplate(
            key="jewellery_stone_or_pattern",
            category_key="jewellery",
            question_text="Specify any unique stone arrangement, dent, repair mark, or size detail.",
            display_order=20,
        ),
    ],
    "clothing": [
        QuestionTemplate(
            key="clothing_size_and_label",
            category_key="clothing",
            question_text="What is the exact size on the tag and any distinctive label or wash-tag detail?",
            display_order=10,
        ),
        QuestionTemplate(
            key="clothing_pocket_or_marks",
            category_key="clothing",
            question_text="Describe any items left in the pockets, alterations, stains, or stitching marks.",
            display_order=20,
        ),
    ],
    "keys": [
        QuestionTemplate(
            key="keys_keychain_and_count",
            category_key="keys",
            question_text="How many keys are on the ring and what distinctive keychain or fob is attached?",
            display_order=10,
        ),
        QuestionTemplate(
            key="keys_brand_or_tag",
            category_key="keys",
            question_text="Describe the brand stamp, color cap, or label on the main key.",
            display_order=20,
        ),
    ],
    "books": [
        QuestionTemplate(
            key="books_name_or_markings",
            category_key="books",
            question_text="Describe any name written inside, bookmarks, highlights, or handwritten notes.",
            display_order=10,
        ),
    ],
    "vehicles": [
        QuestionTemplate(
            key="vehicles_identifier",
            category_key="vehicles",
            question_text="Provide the last 4 characters of the registration/frame number or distinctive accessory detail.",
            display_order=10,
        ),
        QuestionTemplate(
            key="vehicles_marks_or_sticker",
            category_key="vehicles",
            question_text="Describe any stickers, scratches, or custom fittings on the item.",
            display_order=20,
        ),
    ],
    "default": [
        QuestionTemplate(
            key="default_unique_mark",
            category_key="default",
            question_text="Describe a unique mark, scratch, engraving, or hidden feature that proves ownership.",
            display_order=10,
        ),
        QuestionTemplate(
            key="default_context_clue",
            category_key="default",
            question_text="Share any specific detail about the item's accessories, contents, or purchase origin.",
            display_order=20,
        ),
    ],
}

# Explicit category/subcategory slug mappings take precedence over token matching.
# Covers every top-level frontend category slug from frontend/src/lib/constants.ts.
_EXPLICIT_SLUG_TO_BUCKET: dict[str, str] = {
    "electronics": "electronics",
    "mobile-phone": "electronics",
    "mobile-phones": "electronics",
    "phones": "electronics",
    "laptop": "electronics",
    "laptops": "electronics",
    "tablet": "electronics",
    "tablets": "electronics",
    "keyboard": "electronics",
    "keyboards": "electronics",
    "earphones": "electronics",
    "bags": "bags",
    "bags-luggage": "bags",
    "wallets": "wallets",
    "wallet": "wallets",
    "wallets-money": "wallets",
    "documents": "documents",
    "documents-ids": "documents",
    "id-cards": "documents",
    "jewellery": "jewellery",
    "jewelry": "jewellery",
    "jewellery-watches": "jewellery",
    "solid-gold-coins": "jewellery",
    "gold-coins": "jewellery",
    "clothing": "clothing",
    "clothing-accessories": "clothing",
    "bridal-wear": "clothing",
    "eyewear": "clothing",
    "keys": "keys",
    "books": "books",
    "books-stationery": "books",
    "vehicles": "vehicles",
    "vehicles-accessories": "vehicles",
    "other": "default",
}

# Exact word-token mappings (avoids substring collisions like "id" in "video"/"kids"/"solid"/"bridal" or "key" in "keyboard").
_EXACT_TOKEN_TO_BUCKET: tuple[tuple[frozenset[str], str], ...] = (
    (frozenset({
        "electronic", "electronics", "phone", "phones", "mobile", "mobiles", "smartphone", "smartphones",
        "laptop", "laptops", "tablet", "tablets", "earbud", "earbuds", "earphone", "earphones",
        "headphone", "headphones", "camera", "cameras", "charger", "chargers", "gadget", "gadgets",
        "keyboard", "keyboards", "mouse", "powerbank", "smartwatch", "airpods", "speaker", "speakers",
        "usb", "pendrive",
    }), "electronics"),
    (frozenset({
        "bag", "bags", "luggage", "backpack", "backpacks", "purse", "purses",
        "suitcase", "suitcases", "handbag", "handbags", "pouch", "pouches", "satchel", "tote",
    }), "bags"),
    (frozenset({
        "wallet", "wallets", "money", "cash", "cardholder", "cardholders", "billfold",
    }), "wallets"),
    (frozenset({
        "document", "documents", "passport", "passports", "license", "licenses", "licence", "licences",
        "certificate", "certificates", "card", "cards", "id", "ids", "aadhaar", "pan", "voter", "badge",
    }), "documents"),
    (frozenset({
        "jewel", "jewels", "jewellery", "jewelry", "watch", "watches", "ring", "rings",
        "chain", "chains", "necklace", "necklaces", "bracelet", "bracelets", "earring", "earrings",
        "gold", "silver", "coin", "coins", "bangle", "bangles", "pendant", "anklet",
    }), "jewellery"),
    (frozenset({
        "cloth", "clothes", "clothing", "apparel", "wear", "jacket", "jackets", "shirt", "shirts",
        "shoe", "shoes", "glasses", "spectacle", "spectacles", "sunglass", "sunglasses", "eyewear",
        "accessory", "accessories", "umbrella", "umbrellas", "scarf", "coat", "dress", "saree",
        "kurta", "bridal", "hat", "cap", "belt",
    }), "clothing"),
    (frozenset({
        "key", "keys", "keychain", "keychains", "keyfob", "fob", "keyring",
    }), "keys"),
    (frozenset({
        "book", "books", "stationery", "notebook", "notebooks", "diary", "diaries",
        "pen", "pens", "textbook", "textbooks", "folder", "folders", "journal",
    }), "books"),
    (frozenset({
        "vehicle", "vehicles", "helmet", "helmets", "bike", "bikes", "bicycle", "bicycles",
        "car", "cars", "cycle", "cycles", "scooter", "scooters", "motorcycle",
    }), "vehicles"),
)


def resolve_template_bucket(category_slug: str | None, category_name: str | None = None) -> str:
    """Resolve a category/subcategory slug or name to its reusable template bucket without substring collisions."""
    slug_norm = (category_slug or "").strip().lower()
    if slug_norm in _EXPLICIT_SLUG_TO_BUCKET:
        return _EXPLICIT_SLUG_TO_BUCKET[slug_norm]

    haystack = f"{category_slug or ''} {category_name or ''}".lower()
    tokens = set(re.findall(r"[a-z0-9]+", haystack))
    if not tokens:
        return "default"

    for bucket_tokens, bucket in _EXACT_TOKEN_TO_BUCKET:
        if tokens & bucket_tokens:
            return bucket
    return "default"


class VerificationQuestionService:
    """Service managing reusable category question templates and report-scoped questions."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_templates_for_category(
        self,
        category_id: uuid.UUID | None = None,
        subcategory_id: uuid.UUID | None = None,
        category_slug: str | None = None,
    ) -> list[dict]:
        """Return reusable category/subcategory verification question templates (public-safe)."""
        resolved_slug = category_slug
        resolved_name: str | None = None
        parent_slug: str | None = None
        parent_name: str | None = None

        target_cat_id = subcategory_id or category_id
        if target_cat_id is not None:
            cat = (
                await self.db.execute(select(Category).where(Category.id == target_cat_id))
            ).scalar_one_or_none()
            if cat:
                resolved_slug = cat.slug
                resolved_name = cat.name
                if cat.parent_id is not None:
                    parent_cat = (
                        await self.db.execute(select(Category).where(Category.id == cat.parent_id))
                    ).scalar_one_or_none()
                    if parent_cat:
                        parent_slug = parent_cat.slug
                        parent_name = parent_cat.name

        if category_id is not None and subcategory_id is not None and parent_slug is None:
            main_cat = (
                await self.db.execute(select(Category).where(Category.id == category_id))
            ).scalar_one_or_none()
            if main_cat:
                parent_slug = main_cat.slug
                parent_name = main_cat.name

        bucket = resolve_template_bucket(resolved_slug, resolved_name)
        if bucket == "default" and (parent_slug or parent_name):
            bucket = resolve_template_bucket(parent_slug, parent_name)

        templates = CATEGORY_QUESTION_TEMPLATES.get(bucket, CATEGORY_QUESTION_TEMPLATES["default"])
        return [
            {
                "key": t.key,
                "category_key": t.category_key,
                "question_text": t.question_text,
                "display_order": t.display_order,
            }
            for t in templates
        ]

    async def ensure_default_questions_for_report(self, report: Report) -> list[VerificationQuestion]:
        """Ensure a FOUND report has category-based questions materialized in verification_questions."""
        if report.type != ReportType.FOUND:
            return []

        # Lock the report row so concurrent requests cannot race to insert duplicate default questions.
        await self.db.execute(
            select(Report.id).where(Report.id == report.id).with_for_update()
        )

        existing_res = await self.db.execute(
            select(VerificationQuestion)
            .where(VerificationQuestion.report_id == report.id)
            .order_by(VerificationQuestion.display_order.asc(), VerificationQuestion.created_at.asc())
        )
        existing = list(existing_res.scalars().all())
        if existing:
            return existing

        templates = await self.get_templates_for_category(
            category_id=report.category_id,
            subcategory_id=report.subcategory_id,
        )
        created: list[VerificationQuestion] = []
        try:
            async with self.db.begin_nested():
                for t in templates:
                    q = VerificationQuestion(
                        report_id=report.id,
                        question_text=t["question_text"],
                        display_order=t["display_order"],
                        is_active=True,
                        source_template_key=t["key"],
                    )
                    self.db.add(q)
                    created.append(q)
                await self.db.flush()
            return created
        except IntegrityError:
            refetched = await self.db.execute(
                select(VerificationQuestion)
                .where(VerificationQuestion.report_id == report.id)
                .order_by(VerificationQuestion.display_order.asc(), VerificationQuestion.created_at.asc())
            )
            return list(refetched.scalars().all())

    async def list_report_questions(
        self,
        report_id: uuid.UUID,
        include_inactive: bool = False,
        current_user: User | None = None,
    ) -> list[VerificationQuestion]:
        """List active verification questions for a Found report (never exposes expected answers or private clues)."""
        report = (
            await self.db.execute(select(Report).where(Report.id == report_id))
        ).scalar_one_or_none()
        if not report:
            raise NotFoundError("Report not found.")
        if report.type != ReportType.FOUND:
            raise ValidationError("Verification questions are only supported on FOUND reports.")

        # Only report owner or staff may inspect inactive questions
        can_see_inactive = False
        if include_inactive and current_user is not None:
            is_owner = str(report.user_id) == str(current_user.id)
            is_staff = current_user.role in (UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN)
            can_see_inactive = is_owner or is_staff

        # Lazily materialize category templates only for open/active found reports that have none yet
        non_materializable_statuses = (
            ReportStatus.CANCELLED,
            ReportStatus.CLOSED,
            ReportStatus.EXPIRED,
            ReportStatus.RECOVERED,
            ReportStatus.RETURNED,
        )
        if report.status not in non_materializable_statuses:
            existing_count = await self.db.scalar(
                select(func.count(VerificationQuestion.id)).where(
                    VerificationQuestion.report_id == report.id
                )
            )
            if not existing_count:
                await self.ensure_default_questions_for_report(report)
                await self.db.commit()

        stmt = select(VerificationQuestion).where(VerificationQuestion.report_id == report.id)
        if not can_see_inactive:
            stmt = stmt.where(VerificationQuestion.is_active == True)  # noqa: E712
        stmt = stmt.order_by(VerificationQuestion.display_order.asc(), VerificationQuestion.created_at.asc())
        res = await self.db.execute(stmt)
        return list(res.scalars().all())

    async def create_custom_question(
        self,
        report_id: uuid.UUID,
        user: User,
        question_text: str,
        display_order: int = 100,
    ) -> VerificationQuestion:
        """Allow a Found report owner (or Super Admin) to add a custom verification question."""
        report = (
            await self.db.execute(
                select(Report).where(Report.id == report_id).with_for_update()
            )
        ).scalar_one_or_none()
        if not report:
            raise NotFoundError("Report not found.")
        if report.type != ReportType.FOUND:
            raise ValidationError("Custom verification questions can only be added to FOUND reports.")

        is_owner = str(report.user_id) == str(user.id)
        if not (is_owner or user.role == UserRole.SUPER_ADMIN):
            raise ForbiddenError("Only the found report owner or a Super Admin can add verification questions.")

        if report.status in (
            ReportStatus.RECOVERY_IN_PROGRESS,
            ReportStatus.RECOVERED,
            ReportStatus.RETURNED,
            ReportStatus.CANCELLED,
            ReportStatus.CLOSED,
            ReportStatus.EXPIRED,
        ):
            raise ValidationError("Cannot add verification questions while report is in recovery or closed.")

        # Lock question set once any non-cancelled claim exists on this report
        active_claim_exists = await self.db.scalar(
            select(func.count(Claim.id)).where(
                Claim.found_report_id == report.id,
                Claim.status.notin_([ClaimStatus.CANCELLED]),
            )
        )
        if (active_claim_exists or 0) > 0:
            raise ValidationError(
                "Cannot add custom verification questions after claims have been submitted against this report."
            )

        cleaned = question_text.strip()
        if len(cleaned) < 5 or len(cleaned) > 500:
            raise ValidationError("Verification question must be between 5 and 500 characters.")

        # Make sure default templates are materialized before enforcing the active question limit
        total_count = await self.db.scalar(
            select(func.count(VerificationQuestion.id)).where(
                VerificationQuestion.report_id == report.id
            )
        )
        if not total_count:
            await self.ensure_default_questions_for_report(report)

        existing_count = await self.db.scalar(
            select(func.count(VerificationQuestion.id)).where(
                VerificationQuestion.report_id == report.id,
                VerificationQuestion.is_active == True,  # noqa: E712
            )
        )
        if (existing_count or 0) >= 10:
            raise ValidationError("A report can have at most 10 active verification questions.")

        question = VerificationQuestion(
            report_id=report.id,
            question_text=cleaned,
            display_order=display_order,
            is_active=True,
            source_template_key=None,
        )
        self.db.add(question)
        await self.db.flush()

        await AuditService.log_action(
            db=self.db,
            user_id=user.id,
            action="verification_question_created",
            resource_type="report",
            resource_id=report.id,
            new_values={"question_id": str(question.id), "is_custom": True},
            commit=False,
        )
        await self.db.commit()
        await self.db.refresh(question)
        return question

    async def update_question(
        self,
        report_id: uuid.UUID,
        question_id: uuid.UUID,
        user: User,
        question_text: str | None = None,
        is_active: bool | None = None,
        display_order: int | None = None,
    ) -> VerificationQuestion:
        """Allow report owner (or Super Admin) to update/deactivate a question before claims lock it."""
        report = (
            await self.db.execute(
                select(Report).where(Report.id == report_id).with_for_update()
            )
        ).scalar_one_or_none()
        if not report:
            raise NotFoundError("Report not found.")
        if report.type != ReportType.FOUND:
            raise ValidationError("Verification questions are only supported on FOUND reports.")

        is_owner = str(report.user_id) == str(user.id)
        if not (is_owner or user.role == UserRole.SUPER_ADMIN):
            raise ForbiddenError("Only the found report owner or a Super Admin can edit verification questions.")

        if report.status in (
            ReportStatus.RECOVERY_IN_PROGRESS,
            ReportStatus.RECOVERED,
            ReportStatus.RETURNED,
            ReportStatus.CANCELLED,
            ReportStatus.CLOSED,
        ):
            raise ValidationError("Cannot modify verification questions while report is in recovery or closed.")

        # Tampering guard: block editing question text once any active/reviewed claim exists on this report
        if question_text is not None:
            active_claim_exists = await self.db.scalar(
                select(func.count(Claim.id)).where(
                    Claim.found_report_id == report.id,
                    Claim.status.notin_([ClaimStatus.CANCELLED]),
                )
            )
            if (active_claim_exists or 0) > 0:
                raise ValidationError(
                    "Cannot edit verification question wording after claims have been submitted against this report."
                )

        question = (
            await self.db.execute(
                select(VerificationQuestion).where(
                    VerificationQuestion.id == question_id,
                    VerificationQuestion.report_id == report.id,
                )
            )
        ).scalar_one_or_none()
        if not question:
            raise NotFoundError("Verification question not found on this report.")

        if question_text is not None:
            cleaned = question_text.strip()
            if len(cleaned) < 5 or len(cleaned) > 500:
                raise ValidationError("Verification question must be between 5 and 500 characters.")
            question.question_text = cleaned
        if is_active is not None:
            if not is_active and question.is_active:
                from app.models.claim import VerificationAnswer

                answer_count = await self.db.scalar(
                    select(func.count(VerificationAnswer.id)).where(
                        VerificationAnswer.question_id == question.id
                    )
                )
                if (answer_count or 0) > 0:
                    raise ValidationError(
                        "Cannot deactivate a verification question that already has submitted claimant answers."
                    )
            question.is_active = is_active
        if display_order is not None:
            question.display_order = display_order

        await AuditService.log_action(
            db=self.db,
            user_id=user.id,
            action="verification_question_updated",
            resource_type="report",
            resource_id=report.id,
            new_values={
                "question_id": str(question.id),
                "is_active": question.is_active,
            },
            commit=False,
        )
        await self.db.commit()
        await self.db.refresh(question)
        return question
