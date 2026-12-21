"""
FindNest Audit Trail Service.

Logs administrative and security-critical changes to immutable AuditLog records.
"""

from __future__ import annotations

import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit import AuditLog


class AuditService:
    """Service to create and retrieve system audit entries."""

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
    ) -> AuditLog:
        """Create an immutable audit log record."""
        log = AuditLog(
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            old_values=old_values,
            new_values=new_values,
            reason=reason,
            ip_address=ip_address,
        )
        db.add(log)
        if commit:
            await db.commit()
            await db.refresh(log)
        else:
            await db.flush()
        return log
