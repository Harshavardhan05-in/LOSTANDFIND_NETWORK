"""
FindNest Security Officer Assignment Models.

Tracks automated and manual assignments of recovery claims to security officers,
deadlines, workload, and reassignment trails.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class AssignmentStatus(str, enum.Enum):
    """Lifecycle of a claim assignment to an officer."""

    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    REASSIGNED = "reassigned"
    EXPIRED = "expired"


class OfficerAssignment(Base):
    """Assignment record linking an officer to a specific claim review."""

    __tablename__ = "officer_assignments"
    __table_args__ = (
        UniqueConstraint("officer_id", "claim_id", name="uq_officer_claim_assignment"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    officer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    claim_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assigned_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[AssignmentStatus] = mapped_column(
        String(30), default=AssignmentStatus.PENDING, nullable=False, index=True
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    decline_reason: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    notes: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    # Relationships
    officer: Mapped["User"] = relationship("User", foreign_keys=[officer_id], lazy="selectin")  # type: ignore # noqa: F821
    claim: Mapped["Claim"] = relationship("Claim", foreign_keys=[claim_id], lazy="selectin")  # type: ignore # noqa: F821
    assigner: Mapped["User | None"] = relationship("User", foreign_keys=[assigned_by], lazy="selectin")  # type: ignore # noqa: F821
