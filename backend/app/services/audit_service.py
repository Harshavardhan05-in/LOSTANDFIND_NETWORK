"""
FindNest Audit Trail Service.

Creates append-only, tamper-evident SHA-256 hash-chained AuditLog entries,
strips sensitive fields, captures actor identity snapshots & request correlation IDs,
and logs failed privileged operations safely in an isolated transaction.
"""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.request_context import get_client_ip, get_request_id
from app.models.audit import AuditLog

logger = logging.getLogger(__name__)

_SENSITIVE_KEY_FRAGMENTS = (
    "password",
    "secret",
    "token",
    "api_key",
    "apikey",
    "authorization",
    "signature",
    "private_key",
)


def _sanitize_values(data: dict | None) -> dict | None:
    """Recursively redact sensitive keys before persisting audit metadata."""
    if data is None:
        return None
    if not isinstance(data, dict):
        return None

    def _clean(val: Any) -> Any:
        if isinstance(val, dict):
            cleaned: dict[str, Any] = {}
            for k, v in val.items():
                k_lower = str(k).lower()
                if any(frag in k_lower for frag in _SENSITIVE_KEY_FRAGMENTS):
                    cleaned[str(k)] = "[REDACTED]"
                else:
                    cleaned[str(k)] = _clean(v)
            return cleaned
        if isinstance(val, list):
            return [_clean(item) for item in val]
        if isinstance(val, (uuid.UUID, datetime)):
            return str(val)
        return val

    return _clean(data)


def _compute_entry_hash(
    prev_hash: str | None,
    entry_id: uuid.UUID,
    user_id: uuid.UUID | None,
    actor_email: str | None,
    action: str,
    resource_type: str,
    resource_id: uuid.UUID | None,
    entity_label: str | None,
    outcome: str,
    request_id: str | None,
    reason: str | None,
    old_values: dict | None,
    new_values: dict | None,
) -> str:
    """Compute a deterministic SHA-256 digest linking this entry to prev_hash."""
    canonical = json.dumps(
        {
            "prev_hash": prev_hash or "GENESIS",
            "id": str(entry_id),
            "user_id": str(user_id) if user_id else None,
            "actor_email": actor_email,
            "action": action,
            "resource_type": resource_type,
            "resource_id": str(resource_id) if resource_id else None,
            "entity_label": entity_label,
            "outcome": outcome,
            "request_id": request_id,
            "reason": reason,
            "old_values": old_values,
            "new_values": new_values,
        },
        sort_keys=True,
        default=str,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class AuditService:
    """Service to create, query, and verify tamper-evident AuditLog records."""

    @staticmethod
    async def log_action(
        db: AsyncSession,
        user_id: uuid.UUID | None,
        action: str,
        resource_type: str,
        resource_id: uuid.UUID | None = None,
        old_values: dict | None = None,
        new_values: dict | None = None,
        reason: str | None = None,
        ip_address: str | None = None,
        commit: bool = True,
        *,
        actor_email: str | None = None,
        actor_name: str | None = None,
        actor_role: str | None = None,
        entity_label: str | None = None,
        outcome: str = "SUCCESS",
        request_id: str | None = None,
        user_agent: str | None = None,
    ) -> AuditLog:
        """Create an append-only, SHA-256 hash-chained audit log record."""
        sanitized_old = _sanitize_values(old_values)
        sanitized_new = _sanitize_values(new_values)
        eff_req_id = request_id or get_request_id()
        eff_ip = ip_address or get_client_ip()
        eff_outcome = (outcome or "SUCCESS").strip().upper()
        if eff_outcome not in ("SUCCESS", "FAILURE"):
            eff_outcome = "SUCCESS"

        # Lookup actor identity metadata when caller only supplied user_id
        if user_id is not None and not actor_email:
            try:
                from app.models.user import User

                actor_row = (
                    await db.execute(
                        select(User.email, User.first_name, User.last_name, User.role).where(
                            User.id == user_id
                        )
                    )
                ).one_or_none()
                if actor_row:
                    actor_email = actor_row[0]
                    actor_name = actor_name or f"{actor_row[1]} {actor_row[2]}".strip()
                    actor_role = actor_role or (
                        actor_row[3].value if hasattr(actor_row[3], "value") else str(actor_row[3])
                    )
            except Exception:
                pass

        # Chain against the current head of the hash chain (no child referencing its entry_hash).
        # Using a NOT IN subquery avoids random UUIDv4 ordering bugs when entries share a timestamp.
        prev_hash: str | None = None
        try:
            referenced_prevs = select(AuditLog.prev_hash).where(AuditLog.prev_hash.is_not(None))
            prev_row = (
                await db.execute(
                    select(AuditLog.entry_hash)
                    .where(
                        AuditLog.entry_hash.is_not(None),
                        AuditLog.entry_hash.not_in(referenced_prevs),
                    )
                    .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            prev_hash = prev_row
        except Exception:
            prev_hash = None

        entry_id = uuid.uuid4()
        entry_hash = _compute_entry_hash(
            prev_hash=prev_hash,
            entry_id=entry_id,
            user_id=user_id,
            actor_email=actor_email,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            entity_label=entity_label,
            outcome=eff_outcome,
            request_id=eff_req_id,
            reason=reason,
            old_values=sanitized_old,
            new_values=sanitized_new,
        )

        log = AuditLog(
            id=entry_id,
            user_id=user_id,
            actor_email=actor_email,
            actor_name=actor_name,
            actor_role=actor_role,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            entity_label=entity_label[:255] if entity_label else None,
            outcome=eff_outcome,
            request_id=eff_req_id,
            old_values=sanitized_old,
            new_values=sanitized_new,
            reason=reason,
            ip_address=eff_ip,
            user_agent=user_agent[:255] if user_agent else None,
            prev_hash=prev_hash,
            entry_hash=entry_hash,
        )
        db.add(log)
        if commit:
            await db.commit()
            await db.refresh(log)
        else:
            await db.flush()
        return log

    @staticmethod
    async def log_failure(
        db: AsyncSession,
        actor: Any | None,
        action: str,
        resource_type: str,
        resource_id: uuid.UUID | None = None,
        reason: str | None = None,
        error_detail: str | None = None,
        entity_label: str | None = None,
    ) -> None:
        """Persist a FAILURE audit record after rolling back the failed operation."""
        try:
            actor_id = getattr(actor, "id", None) if actor is not None else None
            actor_email = getattr(actor, "email", None) if actor is not None else None
            first = getattr(actor, "first_name", "") if actor is not None else ""
            last = getattr(actor, "last_name", "") if actor is not None else ""
            actor_name = f"{first} {last}".strip() or None
            raw_role = getattr(actor, "role", None) if actor is not None else None
            actor_role = raw_role.value if hasattr(raw_role, "value") else (str(raw_role) if raw_role else None)

            await db.rollback()

            await AuditService.log_action(
                db=db,
                user_id=actor_id,
                actor_email=actor_email,
                actor_name=actor_name,
                actor_role=actor_role,
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                entity_label=entity_label,
                new_values={"error": str(error_detail)[:500]} if error_detail else None,
                reason=reason,
                outcome="FAILURE",
                commit=True,
            )
        except Exception as exc:
            logger.warning("Failed to persist FAILURE audit log for %s: %s", action, exc)

    @staticmethod
    async def verify_hash_chain(db: AsyncSession) -> dict:
        """Recompute and verify SHA-256 hash links across all hash-chained audit entries.

        Walks the chain topologically from genesis (prev_hash=None) using prev_hash links
        so entries created within the same timestamp tick are verified deterministically.
        """
        res = await db.execute(
            select(AuditLog)
            .where(AuditLog.entry_hash.is_not(None))
            .order_by(AuditLog.created_at.asc(), AuditLog.id.asc())
        )
        rows = list(res.scalars().all())
        if not rows:
            return {
                "valid": True,
                "checked_entries": 0,
                "verified_entries": 0,
                "broken_at_id": None,
                "reason": "No hash-chained audit entries present.",
            }

        children_by_prev: dict[str | None, list[AuditLog]] = {}
        for row in rows:
            children_by_prev.setdefault(row.prev_hash, []).append(row)

        if len(children_by_prev.get(None, [])) != 1:
            broken = children_by_prev.get(None, [rows[0]])[0]
            return {
                "valid": False,
                "checked_entries": len(rows),
                "verified_entries": 0,
                "broken_at_id": str(broken.id),
                "reason": "Expected exactly one genesis entry (prev_hash=None) in hash chain.",
            }

        verified = 0
        expected_prev: str | None = None
        while expected_prev in children_by_prev:
            candidates = children_by_prev[expected_prev]
            if len(candidates) > 1:
                return {
                    "valid": False,
                    "checked_entries": len(rows),
                    "verified_entries": verified,
                    "broken_at_id": str(candidates[1].id),
                    "reason": "Fork detected: multiple entries reference the same previous hash.",
                }
            row = candidates[0]
            recomputed = _compute_entry_hash(
                prev_hash=row.prev_hash,
                entry_id=row.id,
                user_id=row.user_id,
                actor_email=row.actor_email,
                action=row.action,
                resource_type=row.resource_type,
                resource_id=row.resource_id,
                entity_label=row.entity_label,
                outcome=row.outcome,
                request_id=row.request_id,
                reason=row.reason,
                old_values=row.old_values,
                new_values=row.new_values,
            )
            if recomputed != row.entry_hash:
                return {
                    "valid": False,
                    "checked_entries": len(rows),
                    "verified_entries": verified,
                    "broken_at_id": str(row.id),
                    "reason": "Entry digest mismatch detected.",
                }
            expected_prev = row.entry_hash
            verified += 1

        if verified != len(rows):
            return {
                "valid": False,
                "checked_entries": len(rows),
                "verified_entries": verified,
                "broken_at_id": str(rows[verified].id),
                "reason": "Disconnected or orphaned entry detected in hash chain.",
            }

        return {
            "valid": True,
            "checked_entries": len(rows),
            "verified_entries": verified,
            "broken_at_id": None,
            "reason": "All hash-chained audit entries verified intact.",
        }
