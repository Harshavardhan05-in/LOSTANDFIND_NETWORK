"""
FindNest Handover Models.

Defines the HandoverRecord and RecoveryRecord models along with
HandoverMethod and HandoverStatus enumerations.
"""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    Time,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class HandoverMethod(str, enum.Enum):
    """Method used for item handover."""

    OFFICER_COORDINATED = "officer_coordinated"
    DIRECT_USER = "direct_user"


class HandoverStatus(str, enum.Enum):
    """Status of a handover process."""

    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    FAILED = "failed"
    DISPUTED = "disputed"


class HandoverRecord(TimestampMixin, Base):
    """Records the handover/exchange process for a claimed item."""

    __tablename__ = "handover_records"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    claim_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"), nullable=False
    )
    method: Mapped[HandoverMethod] = mapped_column(nullable=False)
    scheduled_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    scheduled_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    location_description: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    location_lat: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 8), nullable=True
    )
    location_lon: Mapped[Decimal | None] = mapped_column(
        Numeric(11, 8), nullable=True
    )
    owner_confirmed: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    finder_confirmed: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    officer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[HandoverStatus] = mapped_column(
        default=HandoverStatus.SCHEDULED, nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancelled_reason: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )

    # Relationships
    claim: Mapped[object] = relationship("Claim", lazy="selectin")
    officer: Mapped[object | None] = relationship(
        "User", foreign_keys=[officer_id], lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<HandoverRecord(id={self.id}, status={self.status})>"


class RecoveryRecord(Base):
    """Records a successful recovery of a lost item."""

    __tablename__ = "recovery_records"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    lost_report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), nullable=False
    )
    found_report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), nullable=False
    )
    claim_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    handover_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("handover_records.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    recovery_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    recovered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    verified_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    lost_report: Mapped[object] = relationship(
        "Report", foreign_keys=[lost_report_id], lazy="selectin"
    )
    found_report: Mapped[object] = relationship(
        "Report", foreign_keys=[found_report_id], lazy="selectin"
    )
    claim: Mapped[object] = relationship("Claim", lazy="selectin")
    handover: Mapped[object] = relationship("HandoverRecord", lazy="selectin")
    verifier: Mapped[object | None] = relationship(
        "User", foreign_keys=[verified_by], lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<RecoveryRecord(id={self.id})>"
