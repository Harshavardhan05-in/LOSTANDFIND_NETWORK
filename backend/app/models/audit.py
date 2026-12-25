"""
FindNest Audit Log & Recoverable Deletion Models.

Records administrative, financial, and security-critical actions with immutable
timestamps, actor identity snapshots, outcome tracking, correlation IDs,
tamper-evident SHA-256 hash chaining, and recoverable soft-delete archives.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    JSON,
    String,
    Text,
    event,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class AuditLog(Base):
    """Immutable, append-only audit trail with tamper-evident SHA-256 hash chaining."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_outcome", "outcome"),
        Index("ix_audit_logs_request_id", "request_id"),
        Index("ix_audit_logs_entry_hash", "entry_hash"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Retained actor identity metadata (survives deletion of the admin's user row)
    actor_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    actor_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    actor_role: Mapped[str | None] = mapped_column(String(50), nullable=True)

    action: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True
    )
    resource_type: Mapped[str] = mapped_column(
        String(100), nullable=False, index=True
    )
    resource_id: Mapped[uuid.UUID | None] = mapped_column(
        nullable=True, index=True
    )
    entity_label: Mapped[str | None] = mapped_column(String(255), nullable=True)
    outcome: Mapped[str] = mapped_column(
        String(20), default="SUCCESS", server_default=text("'SUCCESS'"), nullable=False
    )
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    old_values: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )
    new_values: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )
    ip_address: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )
    user_agent: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    reason: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    prev_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    entry_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    # Relationships
    user: Mapped["User | None"] = relationship("User", foreign_keys=[user_id], lazy="selectin")  # type: ignore # noqa: F821


@event.listens_for(AuditLog, "before_update")
def _prevent_audit_log_update(mapper, connection, target) -> None:
    """Enforce application-level append-only immutability for audit logs."""
    raise ValueError("AuditLog entries are append-only and cannot be modified.")


@event.listens_for(AuditLog, "before_delete")
def _prevent_audit_log_delete(mapper, connection, target) -> None:
    """Enforce application-level append-only immutability for audit logs."""
    raise ValueError("AuditLog entries are append-only and cannot be deleted.")


class DeletedRecord(Base):
    """Stores recoverable deletion snapshots across all platform-managed entity types."""

    __tablename__ = "deleted_records"
    __table_args__ = (
        Index("ix_deleted_records_entity", "entity_type", "entity_id"),
        Index("ix_deleted_records_status", "is_restored", "deleted_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    entity_id: Mapped[uuid.UUID] = mapped_column(nullable=False, index=True)
    entity_label: Mapped[str | None] = mapped_column(String(255), nullable=True)
    owner_user_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    # "in_place" (status flipped to DELETED/CANCELLED) or "archived" (row removed, snapshot saved)
    storage_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="in_place")
    previous_state: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    snapshot_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # Retained private/public file path until permanent deletion
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    deleted_by_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True, index=True)
    deleted_by_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    deleted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    is_restored: Mapped[bool] = mapped_column(
        default=False, server_default=text("false"), nullable=False
    )
    restored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    restored_by_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    restored_by_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
