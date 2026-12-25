"""
FindNest Super Admin Control Center Service.

Provides complete, audited Super Admin authority over:
- User accounts (search, inspect, suspend, unsuspend, recoverable delete, restore, restricted permanent delete)
- All platform-managed records (lost/found reports, claims, verification questions/answers,
  appeals, disputes, evidence, report photographs, notifications, support tickets, organizations)
- Bulk deletion with explicit confirmation and per-item failure reporting
- Unified Deleted Records / Recovery archive with file retention until permanent purge
- Permanent, append-only, hash-chained Super Admin audit dashboard, search, CSV export & verification
"""

from __future__ import annotations

import csv
import io
import math
import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog, DeletedRecord
from app.models.claim import (
    AppealStatus,
    Claim,
    ClaimAppeal,
    ClaimEvidence,
    ClaimStatus,
    VerificationAnswer,
    VerificationQuestion,
)
from app.models.dispute import Dispute, DisputeStatus, DisputeType
from app.models.handover import HandoverRecord
from app.models.match import AIMatch
from app.models.notification import DeliveryChannel, DeliveryStatus, Notification, NotificationType
from app.models.organization import Organization, OrgStatus, OrgType
from app.models.payment import PaymentRecord
from app.models.report import Report, ReportPhotograph, ReportStatus, ReportType
from app.models.support import SupportTicket, TicketCategory, TicketPriority, TicketStatus
from app.models.user import AccountStatus, SecurityOfficerProfile, User, UserProfile, UserRole
from app.services.audit_service import AuditService
from app.services.match_service import MatchService
from app.services.storage_service import StorageService


PROTECTED_ENTITY_TYPES: frozenset[str] = frozenset({
    "audit_log",
    "audit_logs",
    "deleted_record",
    "deleted_records",
    "settings",
    "platform_settings",
    "system",
    "alembic_version",
})

SUPPORTED_ENTITY_TYPES: tuple[str, ...] = (
    "lost_report",
    "found_report",
    "claim",
    "verification_question",
    "verification_answer",
    "claim_appeal",
    "dispute",
    "claim_evidence",
    "report_photograph",
    "notification",
    "support_ticket",
    "organization",
)


def _json_safe(val: Any) -> Any:
    if isinstance(val, (uuid.UUID, datetime, date, time, Decimal)):
        return str(val)
    if hasattr(val, "value"):
        return val.value
    if isinstance(val, dict):
        return {str(k): _json_safe(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_json_safe(i) for i in val]
    return val


def _parse_dt(raw: Any) -> datetime | None:
    if raw is None or isinstance(raw, datetime):
        return raw
    try:
        return datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None


def _parse_uuid(raw: Any) -> uuid.UUID | None:
    if raw is None or isinstance(raw, uuid.UUID):
        return raw
    try:
        return uuid.UUID(str(raw))
    except ValueError:
        return None


def _row_to_snapshot(obj: Any, columns: tuple[str, ...]) -> dict[str, Any]:
    return {col: _json_safe(getattr(obj, col, None)) for col in columns}


def _actor_label_fields(actor: User) -> dict[str, str | None]:
    return {
        "actor_email": actor.email,
        "actor_name": f"{actor.first_name} {actor.last_name}".strip() or actor.email,
        "actor_role": actor.role.value if hasattr(actor.role, "value") else str(actor.role),
    }


def _require_entity_type(entity_type: str) -> str:
    norm = (entity_type or "").strip().lower()
    if norm in PROTECTED_ENTITY_TYPES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Entity type '{norm}' is protected and cannot be deleted through moderation controls.",
        )
    if norm not in SUPPORTED_ENTITY_TYPES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Unsupported entity type '{entity_type}'. Supported: {', '.join(SUPPORTED_ENTITY_TYPES)}",
        )
    return norm


async def _delete_storage_file_safe(file_path: str | None, is_private: bool) -> None:
    if not file_path:
        return
    if is_private:
        await run_in_threadpool(StorageService.delete_private_evidence_file, file_path)
    else:
        await run_in_threadpool(StorageService.delete_photo_files, file_path)


class SuperAdminControlService:
    """Comprehensive Super Admin platform control, recovery, and audit management."""

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    async def _count_other_active_super_admins(db: AsyncSession, exclude_id: uuid.UUID) -> int:
        cnt = await db.scalar(
            select(func.count(User.id)).where(
                User.role == UserRole.SUPER_ADMIN,
                User.status == AccountStatus.ACTIVE,
                User.id != exclude_id,
            )
        )
        return int(cnt or 0)

    # ── User Lifecycle Management ─────────────────────────────────────────────

    @staticmethod
    async def get_user_details(db: AsyncSession, user_id: uuid.UUID) -> dict[str, Any]:
        """Retrieve user details, relationship counts, and recent audit activity."""
        user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
        if not user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

        lost_cnt = int(
            await db.scalar(
                select(func.count(Report.id)).where(Report.user_id == user.id, Report.type == ReportType.LOST)
            ) or 0
        )
        found_cnt = int(
            await db.scalar(
                select(func.count(Report.id)).where(Report.user_id == user.id, Report.type == ReportType.FOUND)
            ) or 0
        )
        claims_cnt = int(
            await db.scalar(select(func.count(Claim.id)).where(Claim.claimant_id == user.id)) or 0
        )
        appeals_cnt = int(
            await db.scalar(select(func.count(ClaimAppeal.id)).where(ClaimAppeal.appellant_id == user.id)) or 0
        )
        disputes_cnt = int(
            await db.scalar(select(func.count(Dispute.id)).where(Dispute.raised_by == user.id)) or 0
        )
        payments_cnt = int(
            await db.scalar(
                select(func.count(PaymentRecord.id)).where(
                    or_(PaymentRecord.payer_id == user.id, PaymentRecord.payee_id == user.id)
                )
            ) or 0
        )
        notifs_cnt = int(
            await db.scalar(select(func.count(Notification.id)).where(Notification.user_id == user.id)) or 0
        )
        tickets_cnt = int(
            await db.scalar(select(func.count(SupportTicket.id)).where(SupportTicket.user_id == user.id)) or 0
        )

        recent_logs_res = await db.execute(
            select(AuditLog)
            .where(or_(AuditLog.resource_id == user.id, AuditLog.user_id == user.id))
            .order_by(AuditLog.created_at.desc())
            .limit(15)
        )
        recent_logs = [
            {
                "id": str(lg.id),
                "action": lg.action,
                "resource_type": lg.resource_type,
                "outcome": lg.outcome,
                "reason": lg.reason,
                "actor_email": lg.actor_email,
                "created_at": lg.created_at.isoformat() if lg.created_at else None,
            }
            for lg in recent_logs_res.scalars().all()
        ]

        return {
            "id": str(user.id),
            "email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "phone": user.phone,
            "role": user.role.value if hasattr(user.role, "value") else str(user.role),
            "status": user.status.value if hasattr(user.status, "value") else str(user.status),
            "email_verified": user.email_verified,
            "phone_verified": user.phone_verified,
            "token_version": int(getattr(user, "token_version", 0) or 0),
            "last_login": user.last_login.isoformat() if user.last_login else None,
            "deleted_at": user.deleted_at.isoformat() if user.deleted_at else None,
            "created_at": user.created_at.isoformat() if user.created_at else None,
            "activity_counts": {
                "lost_reports": lost_cnt,
                "found_reports": found_cnt,
                "claims": claims_cnt,
                "appeals": appeals_cnt,
                "disputes": disputes_cnt,
                "payments": payments_cnt,
                "notifications": notifs_cnt,
                "support_tickets": tickets_cnt,
            },
            "recent_audit_events": recent_logs,
        }

    @staticmethod
    async def search_users(
        db: AsyncSession,
        search: str | None = None,
        role: UserRole | None = None,
        account_status: AccountStatus | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        """Paginated user search including suspended and deleted account history."""
        stmt = select(User)
        if role is not None:
            stmt = stmt.where(User.role == role)
        if account_status is not None:
            stmt = stmt.where(User.status == account_status)
        if search and search.strip():
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    User.email.ilike(pattern),
                    User.first_name.ilike(pattern),
                    User.last_name.ilike(pattern),
                    cast(User.id, String).ilike(pattern),
                )
            )
        total = int(await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        res = await db.execute(
            stmt.order_by(User.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list(res.scalars().all())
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

    @staticmethod
    async def suspend_user(
        db: AsyncSession,
        admin_user: User,
        target_id: uuid.UUID,
        reason: str,
    ) -> User:
        """Temporarily suspend a user, invalidate active tokens, preserve all records."""
        clean_reason = (reason or "").strip()
        if len(clean_reason) < 5:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="A suspension reason of at least 5 characters is required.",
            )
        target = (await db.execute(select(User).where(User.id == target_id))).scalar_one_or_none()
        if not target:
            await AuditService.log_failure(
                db, admin_user, "SUSPEND", "user", target_id, reason=clean_reason, error_detail="User not found"
            )
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

        if target.id == admin_user.id:
            await AuditService.log_failure(
                db, admin_user, "SUSPEND", "user", target_id, reason=clean_reason, error_detail="Cannot suspend self"
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Super Admins cannot suspend their own account.",
            )

        if target.role == UserRole.SUPER_ADMIN and target.status == AccountStatus.ACTIVE:
            if await SuperAdminControlService._count_other_active_super_admins(db, target.id) == 0:
                await AuditService.log_failure(
                    db, admin_user, "SUSPEND", "user", target_id, reason=clean_reason,
                    error_detail="Cannot suspend last active Super Admin", entity_label=target.email,
                )
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Cannot suspend the last active Super Admin account.",
                )

        old_status = target.status.value
        target.status = AccountStatus.SUSPENDED
        target.token_version = int(getattr(target, "token_version", 0) or 0) + 1

        await AuditService.log_action(
            db=db,
            user_id=admin_user.id,
            action="SUSPEND",
            resource_type="user",
            resource_id=target.id,
            entity_label=f"{target.first_name} {target.last_name} ({target.email})",
            old_values={"status": old_status},
            new_values={"status": AccountStatus.SUSPENDED.value, "tokens_invalidated": True},
            reason=clean_reason,
            commit=False,
            **_actor_label_fields(admin_user),
        )
        await db.commit()
        await db.refresh(target)
        return target

    @staticmethod
    async def unsuspend_user(
        db: AsyncSession,
        admin_user: User,
        target_id: uuid.UUID,
        reason: str,
    ) -> User:
        """Restore access for a suspended/deactivated user."""
        clean_reason = (reason or "").strip() or "Access restored by Super Admin"
        target = (await db.execute(select(User).where(User.id == target_id))).scalar_one_or_none()
        if not target:
            await AuditService.log_failure(
                db, admin_user, "UNSUSPEND", "user", target_id, reason=clean_reason, error_detail="User not found"
            )
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

        old_status = target.status.value
        target.status = AccountStatus.ACTIVE
        target.deleted_at = None
        target.token_version = int(getattr(target, "token_version", 0) or 0) + 1

        # Mark any open deleted_record for this user as restored
        open_del = (
            await db.execute(
                select(DeletedRecord).where(
                    DeletedRecord.entity_type == "user",
                    DeletedRecord.entity_id == target.id,
                    DeletedRecord.is_restored == False,  # noqa: E712
                )
            )
        ).scalars().all()
        now = datetime.now(timezone.utc)
        for rec in open_del:
            rec.is_restored = True
            rec.restored_at = now
            rec.restored_by_id = admin_user.id
            rec.restored_by_email = admin_user.email

        action = "RESTORE" if old_status == AccountStatus.DELETED.value else "UNSUSPEND"
        await AuditService.log_action(
            db=db,
            user_id=admin_user.id,
            action=action,
            resource_type="user",
            resource_id=target.id,
            entity_label=f"{target.first_name} {target.last_name} ({target.email})",
            old_values={"status": old_status},
            new_values={"status": AccountStatus.ACTIVE.value},
            reason=clean_reason,
            commit=False,
            **_actor_label_fields(admin_user),
        )
        await db.commit()
        await db.refresh(target)
        return target

    @staticmethod
    async def delete_user(
        db: AsyncSession,
        admin_user: User,
        target_id: uuid.UUID,
        reason: str,
        permanent: bool = False,
        confirm_super_admin_delete: bool = False,
    ) -> dict[str, Any]:
        """Soft-delete (recoverable) or permanently delete a user with full relationship safeguards."""
        clean_reason = (reason or "").strip()
        if len(clean_reason) < 5:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="A deletion reason of at least 5 characters is required.",
            )

        target = (await db.execute(select(User).where(User.id == target_id))).scalar_one_or_none()
        if not target:
            await AuditService.log_failure(
                db, admin_user, "DELETE", "user", target_id, reason=clean_reason, error_detail="User not found"
            )
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

        label = f"{target.first_name} {target.last_name} ({target.email})"

        if target.id == admin_user.id:
            await AuditService.log_failure(
                db, admin_user, "DELETE", "user", target_id, reason=clean_reason,
                error_detail="Cannot delete own Super Admin account", entity_label=label,
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Super Admins cannot delete their own account.",
            )

        if target.role == UserRole.SUPER_ADMIN:
            if await SuperAdminControlService._count_other_active_super_admins(db, target.id) == 0:
                await AuditService.log_failure(
                    db, admin_user, "DELETE", "user", target_id, reason=clean_reason,
                    error_detail="Cannot delete last active Super Admin", entity_label=label,
                )
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Cannot delete the last active Super Admin account.",
                )
            if not confirm_super_admin_delete:
                await AuditService.log_failure(
                    db, admin_user, "DELETE", "user", target_id, reason=clean_reason,
                    error_detail="Missing confirm_super_admin_delete confirmation", entity_label=label,
                )
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Deleting another Super Admin requires explicit confirmation (confirm_super_admin_delete=true).",
                )

        if not permanent:
            old_status = target.status.value
            target.status = AccountStatus.DELETED
            target.deleted_at = datetime.now(timezone.utc)
            target.token_version = int(getattr(target, "token_version", 0) or 0) + 1

            db.add(
                DeletedRecord(
                    entity_type="user",
                    entity_id=target.id,
                    entity_label=label,
                    owner_user_id=target.id,
                    storage_mode="in_place",
                    previous_state={"status": old_status},
                    reason=clean_reason,
                    deleted_by_id=admin_user.id,
                    deleted_by_email=admin_user.email,
                )
            )
            await AuditService.log_action(
                db=db,
                user_id=admin_user.id,
                action="DELETE",
                resource_type="user",
                resource_id=target.id,
                entity_label=label,
                old_values={"status": old_status},
                new_values={"status": AccountStatus.DELETED.value, "mode": "recoverable"},
                reason=clean_reason,
                commit=False,
                **_actor_label_fields(admin_user),
            )
            await db.commit()
            return {"success": True, "mode": "recoverable", "user_id": str(target.id)}

        # Permanent deletion safeguards (RESTRICT foreign keys: disputes.raised_by, payment_records.*)
        dispute_cnt = int(
            await db.scalar(select(func.count(Dispute.id)).where(Dispute.raised_by == target.id)) or 0
        )
        payment_cnt = int(
            await db.scalar(
                select(func.count(PaymentRecord.id)).where(
                    or_(PaymentRecord.payer_id == target.id, PaymentRecord.payee_id == target.id)
                )
            ) or 0
        )
        if dispute_cnt > 0 or payment_cnt > 0:
            detail = (
                f"Cannot permanently delete user with retained legal/financial records "
                f"({dispute_cnt} dispute(s), {payment_cnt} payment(s)). Use recoverable deletion instead."
            )
            await AuditService.log_failure(
                db, admin_user, "PERMANENT_DELETE", "user", target_id,
                reason=clean_reason, error_detail=detail, entity_label=label,
            )
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)

        # Collect files to remove ONLY after DB deletion commits cleanly
        report_ids_res = await db.execute(select(Report.id).where(Report.user_id == target.id))
        report_ids = list(report_ids_res.scalars().all())
        photo_paths: list[str] = []
        if report_ids:
            p_res = await db.execute(
                select(ReportPhotograph.file_path).where(ReportPhotograph.report_id.in_(report_ids))
            )
            photo_paths = [p for p in p_res.scalars().all() if p]

        claim_ids_res = await db.execute(
            select(Claim.id).where(
                or_(
                    Claim.claimant_id == target.id,
                    Claim.lost_report_id.in_(report_ids) if report_ids else False,
                    Claim.found_report_id.in_(report_ids) if report_ids else False,
                )
            )
        )
        claim_ids = list(claim_ids_res.scalars().all())
        evidence_paths: list[str] = []
        if claim_ids:
            e_res = await db.execute(
                select(ClaimEvidence.file_path).where(ClaimEvidence.claim_id.in_(claim_ids))
            )
            evidence_paths = [p for p in e_res.scalars().all() if p]

        target_id_val = target.id
        old_snapshot = {
            "email": target.email,
            "role": target.role.value,
            "status": target.status.value,
            "reports_removed": len(report_ids),
            "claims_removed": len(claim_ids),
            "files_scheduled_for_cleanup": len(photo_paths) + len(evidence_paths),
        }

        # Write permanent audit log BEFORE deleting user row (so actor/entity snapshots survive SET NULL)
        await AuditService.log_action(
            db=db,
            user_id=admin_user.id,
            action="PERMANENT_DELETE",
            resource_type="user",
            resource_id=target_id_val,
            entity_label=label,
            old_values=old_snapshot,
            new_values={"mode": "permanent", "deleted": True},
            reason=clean_reason,
            commit=False,
            **_actor_label_fields(admin_user),
        )
        await db.delete(target)
        await db.commit()

        for fp in photo_paths:
            await _delete_storage_file_safe(fp, is_private=False)
        for fp in evidence_paths:
            await _delete_storage_file_safe(fp, is_private=True)

        return {
            "success": True,
            "mode": "permanent",
            "user_id": str(target_id_val),
            "cleaned_files": len(photo_paths) + len(evidence_paths),
        }

    # ── Unified Record Management ─────────────────────────────────────────────

    @staticmethod
    async def list_records(
        db: AsyncSession,
        entity_type: str,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        """List, search, and paginate any supported platform record type."""
        et = _require_entity_type(entity_type)
        items: list[dict[str, Any]] = []
        total = 0

        if et in ("lost_report", "found_report"):
            r_type = ReportType.LOST if et == "lost_report" else ReportType.FOUND
            stmt = select(Report).where(Report.type == r_type)
            if search and search.strip():
                pat = f"%{search.strip()}%"
                stmt = stmt.where(
                    or_(Report.item_name.ilike(pat), Report.description.ilike(pat), cast(Report.id, String).ilike(pat))
                )
            total = int(await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
            rows = (
                await db.execute(stmt.order_by(Report.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
            ).scalars().all()
            items = [
                {
                    "id": str(r.id),
                    "entity_type": et,
                    "label": r.item_name,
                    "status": r.status.value if hasattr(r.status, "value") else str(r.status),
                    "owner_user_id": str(r.user_id),
                    "summary": f"{r.district}, {r.state} • {r.event_date}",
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]
        elif et == "claim":
            stmt = select(Claim)
            if search and search.strip():
                pat = f"%{search.strip()}%"
                stmt = stmt.where(or_(cast(Claim.id, String).ilike(pat), Claim.rejection_reason.ilike(pat)))
            total = int(await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
            rows = (
                await db.execute(stmt.order_by(Claim.submitted_at.desc()).offset((page - 1) * page_size).limit(page_size))
            ).scalars().all()
            items = [
                {
                    "id": str(c.id),
                    "entity_type": et,
                    "label": f"Claim #{str(c.id)[:8]}",
                    "status": c.status.value if hasattr(c.status, "value") else str(c.status),
                    "owner_user_id": str(c.claimant_id),
                    "summary": f"Lost: {str(c.lost_report_id)[:8]} • Found: {str(c.found_report_id)[:8]}",
                    "created_at": c.submitted_at.isoformat() if c.submitted_at else None,
                }
                for c in rows
            ]
        elif et == "verification_question":
            stmt = select(VerificationQuestion)
            if search and search.strip():
                pat = f"%{search.strip()}%"
                stmt = stmt.where(
                    or_(VerificationQuestion.question_text.ilike(pat), cast(VerificationQuestion.id, String).ilike(pat))
                )
            total = int(await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
            rows = (
                await db.execute(
                    stmt.order_by(VerificationQuestion.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
                )
            ).scalars().all()
            items = [
                {
                    "id": str(q.id),
                    "entity_type": et,
                    "label": q.question_text[:80],
                    "status": "active" if q.is_active else "inactive",
                    "owner_user_id": None,
                    "summary": f"Report: {str(q.report_id)[:8]} • {'Template' if q.source_template_key else 'Custom'}",
                    "created_at": q.created_at.isoformat() if q.created_at else None,
                }
                for q in rows
            ]
        elif et == "verification_answer":
            stmt = select(VerificationAnswer)
            if search and search.strip():
                pat = f"%{search.strip()}%"
                stmt = stmt.where(
                    or_(VerificationAnswer.answer_text.ilike(pat), cast(VerificationAnswer.id, String).ilike(pat))
                )
            total = int(await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
            rows = (
                await db.execute(
                    stmt.order_by(VerificationAnswer.submitted_at.desc()).offset((page - 1) * page_size).limit(page_size)
                )
            ).scalars().all()
            items = [
                {
                    "id": str(a.id),
                    "entity_type": et,
                    "label": f"Answer #{str(a.id)[:8]}",
                    "status": "reviewed" if a.is_correct is not None else "submitted",
                    "owner_user_id": None,
                    "summary": f"Claim: {str(a.claim_id)[:8]} • Question: {str(a.question_id)[:8]}",
                    "created_at": a.submitted_at.isoformat() if a.submitted_at else None,
                }
                for a in rows
            ]
        elif et == "claim_appeal":
            stmt = select(ClaimAppeal)
            if search and search.strip():
                pat = f"%{search.strip()}%"
                stmt = stmt.where(or_(ClaimAppeal.appeal_reason.ilike(pat), cast(ClaimAppeal.id, String).ilike(pat)))
            total = int(await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
            rows = (
                await db.execute(
                    stmt.order_by(ClaimAppeal.submitted_at.desc()).offset((page - 1) * page_size).limit(page_size)
                )
            ).scalars().all()
            items = [
                {
                    "id": str(ap.id),
                    "entity_type": et,
                    "label": f"Appeal #{str(ap.id)[:8]}",
                    "status": ap.status.value if hasattr(ap.status, "value") else str(ap.status),
                    "owner_user_id": str(ap.appellant_id),
                    "summary": f"Claim: {str(ap.claim_id)[:8]} • {ap.appeal_reason[:60]}",
                    "created_at": ap.submitted_at.isoformat() if ap.submitted_at else None,
                }
                for ap in rows
            ]
        elif et == "dispute":
            stmt = select(Dispute)
            if search and search.strip():
                pat = f"%{search.strip()}%"
                stmt = stmt.where(or_(Dispute.description.ilike(pat), cast(Dispute.id, String).ilike(pat)))
            total = int(await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
            rows = (
                await db.execute(stmt.order_by(Dispute.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
            ).scalars().all()
            items = [
                {
                    "id": str(d.id),
                    "entity_type": et,
                    "label": f"Dispute ({d.type.value if hasattr(d.type, 'value') else d.type})",
                    "status": d.status.value if hasattr(d.status, "value") else str(d.status),
                    "owner_user_id": str(d.raised_by),
                    "summary": d.description[:80],
                    "created_at": d.created_at.isoformat() if d.created_at else None,
                }
                for d in rows
            ]
        elif et == "claim_evidence":
            stmt = select(ClaimEvidence)
            if search and search.strip():
                pat = f"%{search.strip()}%"
                stmt = stmt.where(
                    or_(ClaimEvidence.description.ilike(pat), ClaimEvidence.evidence_type.ilike(pat), cast(ClaimEvidence.id, String).ilike(pat))
                )
            total = int(await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
            rows = (
                await db.execute(
                    stmt.order_by(ClaimEvidence.submitted_at.desc()).offset((page - 1) * page_size).limit(page_size)
                )
            ).scalars().all()
            items = [
                {
                    "id": str(ev.id),
                    "entity_type": et,
                    "label": f"{ev.evidence_type} (#{str(ev.id)[:8]})",
                    "status": "has_file" if ev.file_path else "text_only",
                    "owner_user_id": None,
                    "summary": f"Claim: {str(ev.claim_id)[:8]} • {(ev.description or 'Evidence file')[:60]}",
                    "created_at": ev.submitted_at.isoformat() if ev.submitted_at else None,
                }
                for ev in rows
            ]
        elif et == "report_photograph":
            stmt = select(ReportPhotograph)
            if search and search.strip():
                pat = f"%{search.strip()}%"
                stmt = stmt.where(
                    or_(ReportPhotograph.content_type.ilike(pat), cast(ReportPhotograph.id, String).ilike(pat))
                )
            total = int(await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
            rows = (
                await db.execute(
                    stmt.order_by(ReportPhotograph.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
                )
            ).scalars().all()
            items = [
                {
                    "id": str(p.id),
                    "entity_type": et,
                    "label": f"Photo #{str(p.id)[:8]}",
                    "status": "primary" if p.is_primary else "secondary",
                    "owner_user_id": None,
                    "summary": f"Report: {str(p.report_id)[:8]} • {p.content_type} • {p.file_size}B",
                    "created_at": p.created_at.isoformat() if p.created_at else None,
                }
                for p in rows
            ]
        elif et == "notification":
            stmt = select(Notification)
            if search and search.strip():
                pat = f"%{search.strip()}%"
                stmt = stmt.where(
                    or_(Notification.title.ilike(pat), Notification.message.ilike(pat), cast(Notification.id, String).ilike(pat))
                )
            total = int(await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
            rows = (
                await db.execute(
                    stmt.order_by(Notification.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
                )
            ).scalars().all()
            items = [
                {
                    "id": str(n.id),
                    "entity_type": et,
                    "label": n.title[:80],
                    "status": "read" if n.is_read else "unread",
                    "owner_user_id": str(n.user_id),
                    "summary": n.message[:80],
                    "created_at": n.created_at.isoformat() if n.created_at else None,
                }
                for n in rows
            ]
        elif et == "support_ticket":
            stmt = select(SupportTicket)
            if search and search.strip():
                pat = f"%{search.strip()}%"
                stmt = stmt.where(
                    or_(
                        SupportTicket.subject.ilike(pat),
                        SupportTicket.ticket_number.ilike(pat),
                        SupportTicket.email.ilike(pat),
                    )
                )
            total = int(await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
            rows = (
                await db.execute(
                    stmt.order_by(SupportTicket.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
                )
            ).scalars().all()
            items = [
                {
                    "id": str(t.id),
                    "entity_type": et,
                    "label": f"{t.ticket_number} — {t.subject[:50]}",
                    "status": t.status.value if hasattr(t.status, "value") else str(t.status),
                    "owner_user_id": str(t.user_id) if t.user_id else None,
                    "summary": f"{t.email} • {t.priority.value if hasattr(t.priority, 'value') else t.priority}",
                    "created_at": t.created_at.isoformat() if t.created_at else None,
                }
                for t in rows
            ]
        elif et == "organization":
            stmt = select(Organization)
            if search and search.strip():
                pat = f"%{search.strip()}%"
                stmt = stmt.where(or_(Organization.name.ilike(pat), cast(Organization.id, String).ilike(pat)))
            total = int(await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
            rows = (
                await db.execute(
                    stmt.order_by(Organization.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
                )
            ).scalars().all()
            items = [
                {
                    "id": str(o.id),
                    "entity_type": et,
                    "label": o.name,
                    "status": o.status.value if hasattr(o.status, "value") else str(o.status),
                    "owner_user_id": None,
                    "summary": f"{o.type.value if hasattr(o.type, 'value') else o.type} • {o.district or o.state or ''}",
                    "created_at": o.created_at.isoformat() if o.created_at else None,
                }
                for o in rows
            ]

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

    @staticmethod
    async def delete_record(
        db: AsyncSession,
        admin_user: User,
        entity_type: str,
        record_id: uuid.UUID,
        reason: str,
        permanent: bool = False,
        force: bool = False,
    ) -> dict[str, Any]:
        """Recoverably delete (archive) or permanently delete any supported platform record."""
        et = _require_entity_type(entity_type)
        clean_reason = (reason or "").strip()
        if len(clean_reason) < 5:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="A deletion reason of at least 5 characters is required.",
            )

        if et in ("lost_report", "found_report"):
            report = (await db.execute(select(Report).where(Report.id == record_id))).scalar_one_or_none()
            if not report:
                await AuditService.log_failure(db, admin_user, "DELETE", et, record_id, reason=clean_reason, error_detail="Report not found")
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

            active_claims = int(
                await db.scalar(
                    select(func.count(Claim.id)).where(
                        or_(Claim.lost_report_id == report.id, Claim.found_report_id == report.id),
                        Claim.status.in_([ClaimStatus.PENDING, ClaimStatus.UNDER_REVIEW, ClaimStatus.MORE_EVIDENCE_REQUIRED, ClaimStatus.APPEALED, ClaimStatus.APPROVED]),
                    )
                ) or 0
            )
            if active_claims > 0 and not force:
                detail = f"Report has {active_claims} active claim(s)/appeal(s). Pass force=true to proceed."
                await AuditService.log_failure(db, admin_user, "DELETE", et, record_id, reason=clean_reason, error_detail=detail, entity_label=report.item_name)
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)

            label = report.item_name
            old_status = report.status.value if hasattr(report.status, "value") else str(report.status)

            if not permanent:
                report.status = ReportStatus.CANCELLED
                await MatchService.expire_matches_for_reports(db, [report.id])
                db.add(
                    DeletedRecord(
                        entity_type=et,
                        entity_id=report.id,
                        entity_label=label,
                        owner_user_id=report.user_id,
                        storage_mode="in_place",
                        previous_state={"status": old_status},
                        reason=clean_reason,
                        deleted_by_id=admin_user.id,
                        deleted_by_email=admin_user.email,
                    )
                )
                await AuditService.log_action(
                    db=db, user_id=admin_user.id, action="DELETE", resource_type=et,
                    resource_id=report.id, entity_label=label,
                    old_values={"status": old_status}, new_values={"status": ReportStatus.CANCELLED.value, "mode": "recoverable"},
                    reason=clean_reason, commit=False, **_actor_label_fields(admin_user),
                )
                await db.commit()
                return {"success": True, "mode": "recoverable", "entity_type": et, "id": str(report.id)}

            # Permanent delete report + cleanup photos & linked evidence files
            p_res = await db.execute(select(ReportPhotograph.file_path).where(ReportPhotograph.report_id == report.id))
            photo_paths = [p for p in p_res.scalars().all() if p]
            c_res = await db.execute(select(Claim.id).where(or_(Claim.lost_report_id == report.id, Claim.found_report_id == report.id)))
            c_ids = list(c_res.scalars().all())
            ev_paths: list[str] = []
            if c_ids:
                e_res = await db.execute(select(ClaimEvidence.file_path).where(ClaimEvidence.claim_id.in_(c_ids)))
                ev_paths = [p for p in e_res.scalars().all() if p]

            await AuditService.log_action(
                db=db, user_id=admin_user.id, action="PERMANENT_DELETE", resource_type=et,
                resource_id=report.id, entity_label=label,
                old_values={"status": old_status, "photos": len(photo_paths), "linked_claims": len(c_ids)},
                new_values={"mode": "permanent", "deleted": True},
                reason=clean_reason, commit=False, **_actor_label_fields(admin_user),
            )
            await db.delete(report)
            await db.commit()
            for fp in photo_paths:
                await _delete_storage_file_safe(fp, is_private=False)
            for fp in ev_paths:
                await _delete_storage_file_safe(fp, is_private=True)
            return {"success": True, "mode": "permanent", "entity_type": et, "id": str(record_id)}

        if et == "claim":
            claim = (await db.execute(select(Claim).where(Claim.id == record_id))).scalar_one_or_none()
            if not claim:
                await AuditService.log_failure(db, admin_user, "DELETE", et, record_id, reason=clean_reason, error_detail="Claim not found")
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Claim not found.")

            if claim.status in (ClaimStatus.APPEALED, ClaimStatus.APPROVED) and not force:
                detail = f"Claim is in {claim.status.value} status. Pass force=true to proceed."
                await AuditService.log_failure(db, admin_user, "DELETE", et, record_id, reason=clean_reason, error_detail=detail)
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)

            label = f"Claim #{str(claim.id)[:8]}"
            old_status = claim.status.value if hasattr(claim.status, "value") else str(claim.status)

            if not permanent:
                claim.status = ClaimStatus.CANCELLED
                db.add(
                    DeletedRecord(
                        entity_type=et, entity_id=claim.id, entity_label=label,
                        owner_user_id=claim.claimant_id, storage_mode="in_place",
                        previous_state={"status": old_status}, reason=clean_reason,
                        deleted_by_id=admin_user.id, deleted_by_email=admin_user.email,
                    )
                )
                await AuditService.log_action(
                    db=db, user_id=admin_user.id, action="DELETE", resource_type=et,
                    resource_id=claim.id, entity_label=label,
                    old_values={"status": old_status}, new_values={"status": ClaimStatus.CANCELLED.value, "mode": "recoverable"},
                    reason=clean_reason, commit=False, **_actor_label_fields(admin_user),
                )
                await db.commit()
                return {"success": True, "mode": "recoverable", "entity_type": et, "id": str(claim.id)}

            e_res = await db.execute(select(ClaimEvidence.file_path).where(ClaimEvidence.claim_id == claim.id))
            ev_paths = [p for p in e_res.scalars().all() if p]
            await AuditService.log_action(
                db=db, user_id=admin_user.id, action="PERMANENT_DELETE", resource_type=et,
                resource_id=claim.id, entity_label=label,
                old_values={"status": old_status, "evidence_files": len(ev_paths)},
                new_values={"mode": "permanent", "deleted": True},
                reason=clean_reason, commit=False, **_actor_label_fields(admin_user),
            )
            await db.delete(claim)
            await db.commit()
            for fp in ev_paths:
                await _delete_storage_file_safe(fp, is_private=True)
            return {"success": True, "mode": "permanent", "entity_type": et, "id": str(record_id)}

        # Archived snapshot deletion for remaining entity types (hides immediately from all live APIs!)
        model_specs: dict[str, tuple[Any, tuple[str, ...], str | None, bool]] = {
            "verification_question": (
                VerificationQuestion,
                ("id", "report_id", "question_text", "display_order", "is_active", "source_template_key", "created_at"),
                None, False,
            ),
            "verification_answer": (
                VerificationAnswer,
                ("id", "question_id", "claim_id", "answer_text", "is_correct", "reviewed_by", "submitted_at"),
                None, False,
            ),
            "claim_appeal": (
                ClaimAppeal,
                ("id", "claim_id", "appellant_id", "status", "appeal_reason", "original_status",
                 "original_reviewer_id", "original_rejection_reason", "original_reviewed_at",
                 "assigned_reviewer_id", "decided_by_id", "decision_reason", "decision_notes",
                 "submitted_at", "assigned_at", "decided_at"),
                None, False,
            ),
            "dispute": (
                Dispute,
                ("id", "claim_id", "payment_id", "handover_id", "raised_by", "assigned_to",
                 "type", "description", "status", "resolution", "resolved_at", "evidence_json"),
                None, False,
            ),
            "claim_evidence": (
                ClaimEvidence,
                ("id", "claim_id", "evidence_type", "file_path", "file_url", "description", "submitted_at"),
                "file_path", True,
            ),
            "report_photograph": (
                ReportPhotograph,
                ("id", "report_id", "file_path", "file_url", "thumbnail_url", "order", "is_primary", "content_type", "file_size", "created_at"),
                "file_path", False,
            ),
            "notification": (
                Notification,
                ("id", "user_id", "type", "title", "message", "data", "is_read", "read_at",
                 "delivery_channel", "delivery_status", "retry_count", "reference_type", "reference_id", "created_at"),
                None, False,
            ),
            "support_ticket": (
                SupportTicket,
                ("id", "user_id", "name", "email", "phone", "subject", "category", "description",
                 "status", "priority", "assigned_to", "ticket_number", "attachment_url"),
                None, False,
            ),
            "organization": (
                Organization,
                ("id", "name", "type", "description", "address", "state", "district", "city",
                 "contact_email", "contact_phone", "status", "verified_by", "verified_at"),
                None, False,
            ),
        }

        model_cls, cols, file_col, is_private = model_specs[et]
        obj = (await db.execute(select(model_cls).where(model_cls.id == record_id))).scalar_one_or_none()
        if not obj:
            await AuditService.log_failure(db, admin_user, "DELETE", et, record_id, reason=clean_reason, error_detail="Record not found")
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{et} record not found.")

        snap = _row_to_snapshot(obj, cols)
        file_path_val = getattr(obj, file_col, None) if file_col else None
        owner_id = (
            getattr(obj, "user_id", None)
            or getattr(obj, "appellant_id", None)
            or getattr(obj, "raised_by", None)
        )
        label = (
            snap.get("title")
            or snap.get("subject")
            or snap.get("name")
            or (str(snap.get("question_text"))[:80] if snap.get("question_text") else None)
            or f"{et} #{str(record_id)[:8]}"
        )

        # Redact private evidence/answer text inside AuditLog metadata while preserving full snapshot in DeletedRecord
        audit_old = dict(snap)
        if et == "verification_answer":
            audit_old["answer_text"] = "[REDACTED]"

        if not permanent:
            db.add(
                DeletedRecord(
                    entity_type=et, entity_id=record_id, entity_label=label,
                    owner_user_id=owner_id, storage_mode="archived",
                    snapshot_json=snap, file_path=file_path_val, reason=clean_reason,
                    deleted_by_id=admin_user.id, deleted_by_email=admin_user.email,
                )
            )
            await AuditService.log_action(
                db=db, user_id=admin_user.id, action="DELETE", resource_type=et,
                resource_id=record_id, entity_label=label,
                old_values=audit_old, new_values={"mode": "recoverable"},
                reason=clean_reason, commit=False, **_actor_label_fields(admin_user),
            )
            await db.delete(obj)
            await db.commit()
            return {"success": True, "mode": "recoverable", "entity_type": et, "id": str(record_id)}

        await AuditService.log_action(
            db=db, user_id=admin_user.id, action="PERMANENT_DELETE", resource_type=et,
            resource_id=record_id, entity_label=label,
            old_values=audit_old, new_values={"mode": "permanent", "deleted": True},
            reason=clean_reason, commit=False, **_actor_label_fields(admin_user),
        )
        await db.delete(obj)
        await db.commit()
        if file_path_val:
            await _delete_storage_file_safe(file_path_val, is_private=is_private)
        return {"success": True, "mode": "permanent", "entity_type": et, "id": str(record_id)}

    @staticmethod
    async def bulk_delete_records(
        db: AsyncSession,
        admin_user: User,
        entity_type: str,
        record_ids: list[uuid.UUID],
        reason: str,
        permanent: bool = False,
        force: bool = False,
        confirm: bool = False,
    ) -> dict[str, Any]:
        """Execute explicitly confirmed bulk deletion with per-item result tracking."""
        if not confirm:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Bulk deletion requires explicit confirmation (confirm=true).",
            )
        _require_entity_type(entity_type)
        succeeded: list[str] = []
        failed: list[dict[str, str]] = []
        for rid in record_ids:
            try:
                await SuperAdminControlService.delete_record(
                    db=db, admin_user=admin_user, entity_type=entity_type,
                    record_id=rid, reason=reason, permanent=permanent, force=force,
                )
                succeeded.append(str(rid))
            except HTTPException as exc:
                failed.append({"id": str(rid), "error": str(exc.detail)})
        return {
            "entity_type": entity_type,
            "mode": "permanent" if permanent else "recoverable",
            "requested": len(record_ids),
            "succeeded": succeeded,
            "failed": failed,
        }

    # ── Deleted Records & Recovery ────────────────────────────────────────────

    @staticmethod
    async def list_deleted_records(
        db: AsyncSession,
        entity_type: str | None = None,
        include_restored: bool = False,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> dict[str, Any]:
        stmt = select(DeletedRecord)
        if not include_restored:
            stmt = stmt.where(DeletedRecord.is_restored == False)  # noqa: E712
        if entity_type and entity_type != "all":
            stmt = stmt.where(DeletedRecord.entity_type == entity_type.lower())
        if search and search.strip():
            pat = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    DeletedRecord.entity_label.ilike(pat),
                    DeletedRecord.reason.ilike(pat),
                    cast(DeletedRecord.entity_id, String).ilike(pat),
                )
            )
        total = int(await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = (
            await db.execute(
                stmt.order_by(DeletedRecord.deleted_at.desc()).offset((page - 1) * page_size).limit(page_size)
            )
        ).scalars().all()
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return {
            "items": [
                {
                    "id": str(r.id),
                    "entity_type": r.entity_type,
                    "entity_id": str(r.entity_id),
                    "entity_label": r.entity_label,
                    "owner_user_id": str(r.owner_user_id) if r.owner_user_id else None,
                    "storage_mode": r.storage_mode,
                    "has_file": bool(r.file_path),
                    "reason": r.reason,
                    "deleted_by_email": r.deleted_by_email,
                    "deleted_at": r.deleted_at.isoformat() if r.deleted_at else None,
                    "is_restored": r.is_restored,
                    "restored_at": r.restored_at.isoformat() if r.restored_at else None,
                    "restored_by_email": r.restored_by_email,
                }
                for r in rows
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "has_next": page < total_pages,
            "has_prev": page > 1,
        }

    @staticmethod
    async def restore_deleted_record(
        db: AsyncSession,
        admin_user: User,
        deleted_id: uuid.UUID,
        reason: str = "Restored by Super Admin",
    ) -> dict[str, Any]:
        rec = (await db.execute(select(DeletedRecord).where(DeletedRecord.id == deleted_id))).scalar_one_or_none()
        if not rec:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deleted record archive not found.")
        if rec.is_restored:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Record has already been restored.")

        et = rec.entity_type
        if rec.storage_mode == "in_place":
            prev_status = (rec.previous_state or {}).get("status")
            if et == "user":
                user = (await db.execute(select(User).where(User.id == rec.entity_id))).scalar_one_or_none()
                if not user:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Original user no longer exists.")
                user.status = AccountStatus(prev_status) if prev_status in [s.value for s in AccountStatus if s != AccountStatus.DELETED] else AccountStatus.ACTIVE
                user.deleted_at = None
                user.token_version = int(getattr(user, "token_version", 0) or 0) + 1
            elif et in ("lost_report", "found_report"):
                report = (await db.execute(select(Report).where(Report.id == rec.entity_id))).scalar_one_or_none()
                if not report:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Original report no longer exists.")
                report.status = ReportStatus(prev_status) if prev_status in [s.value for s in ReportStatus] else ReportStatus.ACTIVE
            elif et == "claim":
                claim = (await db.execute(select(Claim).where(Claim.id == rec.entity_id))).scalar_one_or_none()
                if not claim:
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Original claim no longer exists.")
                claim.status = ClaimStatus(prev_status) if prev_status in [s.value for s in ClaimStatus] else ClaimStatus.PENDING
        else:
            s = rec.snapshot_json or {}
            if et == "verification_question":
                db.add(VerificationQuestion(
                    id=_parse_uuid(s["id"]), report_id=_parse_uuid(s["report_id"]),
                    question_text=s["question_text"], display_order=s.get("display_order", 0),
                    is_active=bool(s.get("is_active", True)), source_template_key=s.get("source_template_key"),
                ))
            elif et == "verification_answer":
                db.add(VerificationAnswer(
                    id=_parse_uuid(s["id"]), question_id=_parse_uuid(s["question_id"]),
                    claim_id=_parse_uuid(s["claim_id"]), answer_text=s["answer_text"],
                    is_correct=s.get("is_correct"), reviewed_by=_parse_uuid(s.get("reviewed_by")),
                ))
            elif et == "claim_appeal":
                db.add(ClaimAppeal(
                    id=_parse_uuid(s["id"]), claim_id=_parse_uuid(s["claim_id"]),
                    appellant_id=_parse_uuid(s["appellant_id"]), status=AppealStatus(s["status"]),
                    appeal_reason=s["appeal_reason"], original_status=s.get("original_status", "rejected"),
                    original_reviewer_id=_parse_uuid(s.get("original_reviewer_id")),
                    original_rejection_reason=s.get("original_rejection_reason"),
                    original_reviewed_at=_parse_dt(s.get("original_reviewed_at")),
                    assigned_reviewer_id=_parse_uuid(s.get("assigned_reviewer_id")),
                    decided_by_id=_parse_uuid(s.get("decided_by_id")),
                    decision_reason=s.get("decision_reason"), decision_notes=s.get("decision_notes"),
                    assigned_at=_parse_dt(s.get("assigned_at")), decided_at=_parse_dt(s.get("decided_at")),
                ))
            elif et == "dispute":
                db.add(Dispute(
                    id=_parse_uuid(s["id"]), claim_id=_parse_uuid(s.get("claim_id")),
                    payment_id=_parse_uuid(s.get("payment_id")), handover_id=_parse_uuid(s.get("handover_id")),
                    raised_by=_parse_uuid(s["raised_by"]), assigned_to=_parse_uuid(s.get("assigned_to")),
                    type=DisputeType(s["type"]), description=s["description"],
                    status=DisputeStatus(s["status"]), resolution=s.get("resolution"),
                    resolved_at=_parse_dt(s.get("resolved_at")), evidence_json=s.get("evidence_json"),
                ))
            elif et == "claim_evidence":
                db.add(ClaimEvidence(
                    id=_parse_uuid(s["id"]), claim_id=_parse_uuid(s["claim_id"]),
                    evidence_type=s["evidence_type"], file_path=s.get("file_path"),
                    file_url=s.get("file_url"), description=s.get("description"),
                ))
            elif et == "report_photograph":
                db.add(ReportPhotograph(
                    id=_parse_uuid(s["id"]), report_id=_parse_uuid(s["report_id"]),
                    file_path=s["file_path"], file_url=s["file_url"], thumbnail_url=s.get("thumbnail_url"),
                    order=s.get("order", 0), is_primary=bool(s.get("is_primary", False)),
                    content_type=s["content_type"], file_size=int(s["file_size"]),
                ))
            elif et == "notification":
                db.add(Notification(
                    id=_parse_uuid(s["id"]), user_id=_parse_uuid(s["user_id"]),
                    type=NotificationType(s["type"]), title=s["title"], message=s["message"],
                    data=s.get("data"), is_read=bool(s.get("is_read", False)),
                    read_at=_parse_dt(s.get("read_at")),
                    delivery_channel=DeliveryChannel(s.get("delivery_channel", "in_app")),
                    delivery_status=DeliveryStatus(s.get("delivery_status", "pending")),
                    retry_count=int(s.get("retry_count", 0)),
                    reference_type=s.get("reference_type"), reference_id=_parse_uuid(s.get("reference_id")),
                ))
            elif et == "support_ticket":
                db.add(SupportTicket(
                    id=_parse_uuid(s["id"]), user_id=_parse_uuid(s.get("user_id")),
                    name=s["name"], email=s["email"], phone=s.get("phone"),
                    subject=s["subject"], category=TicketCategory(s["category"]),
                    description=s["description"], status=TicketStatus(s["status"]),
                    priority=TicketPriority(s["priority"]), assigned_to=_parse_uuid(s.get("assigned_to")),
                    ticket_number=s["ticket_number"], attachment_url=s.get("attachment_url"),
                ))
            elif et == "organization":
                db.add(Organization(
                    id=_parse_uuid(s["id"]), name=s["name"], type=OrgType(s["type"]),
                    description=s.get("description"), address=s.get("address"),
                    state=s.get("state"), district=s.get("district"), city=s.get("city"),
                    contact_email=s.get("contact_email"), contact_phone=s.get("contact_phone"),
                    status=OrgStatus(s["status"]), verified_by=_parse_uuid(s.get("verified_by")),
                    verified_at=_parse_dt(s.get("verified_at")),
                ))

        now = datetime.now(timezone.utc)
        rec.is_restored = True
        rec.restored_at = now
        rec.restored_by_id = admin_user.id
        rec.restored_by_email = admin_user.email

        await AuditService.log_action(
            db=db, user_id=admin_user.id, action="RESTORE", resource_type=et,
            resource_id=rec.entity_id, entity_label=rec.entity_label,
            old_values={"deleted": True}, new_values={"restored": True},
            reason=reason, commit=False, **_actor_label_fields(admin_user),
        )
        await db.commit()
        return {"success": True, "entity_type": et, "entity_id": str(rec.entity_id), "restored_at": now.isoformat()}

    @staticmethod
    async def purge_deleted_record(
        db: AsyncSession,
        admin_user: User,
        deleted_id: uuid.UUID,
        reason: str,
        confirm_permanent: bool = False,
    ) -> dict[str, Any]:
        """Permanently purge a recoverable archive entry and clean up retained files."""
        if not confirm_permanent:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Permanent purge requires explicit confirmation (confirm_permanent=true).",
            )
        clean_reason = (reason or "").strip()
        if len(clean_reason) < 5:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="A reason of at least 5 characters is required.",
            )
        rec = (await db.execute(select(DeletedRecord).where(DeletedRecord.id == deleted_id))).scalar_one_or_none()
        if not rec:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deleted record archive not found.")

        et = rec.entity_type
        entity_id = rec.entity_id
        label = rec.entity_label
        fp = rec.file_path
        is_private = et == "claim_evidence"

        # If in-place record still exists, permanently remove it through delete_record safeguards
        if rec.storage_mode == "in_place" and not rec.is_restored:
            if et == "user":
                await SuperAdminControlService.delete_user(
                    db=db, admin_user=admin_user, target_id=entity_id,
                    reason=clean_reason, permanent=True, confirm_super_admin_delete=True,
                )
            else:
                await SuperAdminControlService.delete_record(
                    db=db, admin_user=admin_user, entity_type=et,
                    record_id=entity_id, reason=clean_reason, permanent=True, force=True,
                )
            rec_fresh = (await db.execute(select(DeletedRecord).where(DeletedRecord.id == deleted_id))).scalar_one_or_none()
            if rec_fresh:
                await db.delete(rec_fresh)
                await db.commit()
            return {"success": True, "mode": "permanent_purge", "entity_type": et, "entity_id": str(entity_id)}

        await AuditService.log_action(
            db=db, user_id=admin_user.id, action="PERMANENT_DELETE", resource_type=et,
            resource_id=entity_id, entity_label=label,
            old_values={"archived_deleted_id": str(deleted_id), "had_file": bool(fp)},
            new_values={"purged": True},
            reason=clean_reason, commit=False, **_actor_label_fields(admin_user),
        )
        await db.delete(rec)
        await db.commit()
        if fp:
            await _delete_storage_file_safe(fp, is_private=is_private)
        return {"success": True, "mode": "permanent_purge", "entity_type": et, "entity_id": str(entity_id)}

    # ── Audit History Dashboard, Search & Export ──────────────────────────────

    @staticmethod
    async def get_audit_summary(db: AsyncSession) -> dict[str, Any]:
        total_actions = int(await db.scalar(select(func.count(AuditLog.id))) or 0)
        deleted_users = int(
            await db.scalar(
                select(func.count(AuditLog.id)).where(
                    AuditLog.resource_type == "user",
                    AuditLog.action.in_(["DELETE", "PERMANENT_DELETE"]),
                    AuditLog.outcome == "SUCCESS",
                )
            ) or 0
        )
        deleted_records = int(
            await db.scalar(
                select(func.count(AuditLog.id)).where(
                    AuditLog.action.in_(["DELETE", "PERMANENT_DELETE"]),
                    AuditLog.outcome == "SUCCESS",
                )
            ) or 0
        )
        suspended_users = int(
            await db.scalar(select(func.count(User.id)).where(User.status == AccountStatus.SUSPENDED)) or 0
        )
        failed_actions = int(
            await db.scalar(select(func.count(AuditLog.id)).where(AuditLog.outcome == "FAILURE")) or 0
        )
        recoverable_count = int(
            await db.scalar(
                select(func.count(DeletedRecord.id)).where(DeletedRecord.is_restored == False)  # noqa: E712
            ) or 0
        )
        return {
            "total_actions": total_actions,
            "total_deleted_users": deleted_users,
            "total_deleted_records": deleted_records,
            "total_suspended_users": suspended_users,
            "total_failed_actions": failed_actions,
            "recoverable_deleted_records": recoverable_count,
        }

    @staticmethod
    async def search_audit_logs(
        db: AsyncSession,
        search: str | None = None,
        action: str | None = None,
        entity_type: str | None = None,
        outcome: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        page: int = 1,
        page_size: int = 25,
    ) -> dict[str, Any]:
        stmt = select(AuditLog)
        if action and action != "all":
            stmt = stmt.where(AuditLog.action == action)
        if entity_type and entity_type != "all":
            stmt = stmt.where(AuditLog.resource_type == entity_type)
        if outcome and outcome != "all":
            stmt = stmt.where(AuditLog.outcome == outcome.upper())
        if date_from is not None:
            stmt = stmt.where(AuditLog.created_at >= datetime.combine(date_from, time.min, tzinfo=timezone.utc))
        if date_to is not None:
            stmt = stmt.where(AuditLog.created_at <= datetime.combine(date_to, time.max, tzinfo=timezone.utc))
        if search and search.strip():
            pat = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    cast(AuditLog.resource_id, String).ilike(pat),
                    cast(AuditLog.user_id, String).ilike(pat),
                    AuditLog.actor_email.ilike(pat),
                    AuditLog.actor_name.ilike(pat),
                    AuditLog.action.ilike(pat),
                    AuditLog.entity_label.ilike(pat),
                    AuditLog.request_id.ilike(pat),
                    AuditLog.reason.ilike(pat),
                )
            )
        total = int(await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
        rows = (
            await db.execute(
                stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).scalars().all()
        total_pages = math.ceil(total / page_size) if total > 0 else 0
        return {
            "items": rows,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "has_next": page < total_pages,
            "has_prev": page > 1,
        }

    @staticmethod
    async def export_audit_logs_csv(
        db: AsyncSession,
        search: str | None = None,
        action: str | None = None,
        entity_type: str | None = None,
        outcome: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        limit: int = 1000,
    ) -> str:
        page_res = await SuperAdminControlService.search_audit_logs(
            db=db, search=search, action=action, entity_type=entity_type,
            outcome=outcome, date_from=date_from, date_to=date_to,
            page=1, page_size=min(limit, 1000),
        )
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "id", "created_at_utc", "outcome", "action", "entity_type",
            "resource_id", "entity_label", "actor_id", "actor_email", "actor_name",
            "actor_role", "reason", "request_id", "ip_address", "prev_hash", "entry_hash",
        ])
        for row in page_res["items"]:
            writer.writerow([
                str(row.id),
                row.created_at.isoformat() if row.created_at else "",
                row.outcome,
                row.action,
                row.resource_type,
                str(row.resource_id) if row.resource_id else "",
                row.entity_label or "",
                str(row.user_id) if row.user_id else "",
                row.actor_email or "",
                row.actor_name or "",
                row.actor_role or "",
                row.reason or "",
                row.request_id or "",
                row.ip_address or "",
                row.prev_hash or "",
                row.entry_hash or "",
            ])
        return buf.getvalue()
