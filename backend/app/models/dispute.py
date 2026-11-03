"""
FindNest Dispute Models.

Defines models for claims, payment, or handover disputes requiring
officer investigation and Super Admin resolution.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    ForeignKey,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class DisputeType(str, enum.Enum):
    """Types of disputes supported in the system."""

    CLAIM_DISPUTE = "claim_dispute"
    PAYMENT_DISPUTE = "payment_dispute"
    HANDOVER_DISPUTE = "handover_dispute"
    FRAUD_REPORT = "fraud_report"


class DisputeStatus(str, enum.Enum):
    """Status lifecycle of a dispute."""

    OPEN = "open"
    INVESTIGATING = "investigating"
    RESOLVED = "resolved"
    CLOSED = "closed"
    ESCALATED = "escalated"


class Dispute(TimestampMixin, Base):
    """Dispute investigation record."""

    __tablename__ = "disputes"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    claim_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("claims.id", ondelete="SET NULL"), nullable=True, index=True
    )
    payment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("payment_records.id", ondelete="SET NULL"), nullable=True, index=True
    )
    handover_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("handover_records.id", ondelete="SET NULL"), nullable=True, index=True
    )
    raised_by: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    type: Mapped[DisputeType] = mapped_column(
        String(30), nullable=False, index=True
    )
    description: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    status: Mapped[DisputeStatus] = mapped_column(
        String(30), default=DisputeStatus.OPEN, nullable=False, index=True
    )
    resolution: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    evidence_json: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )

    # Relationships
    claim: Mapped["Claim"] = relationship("Claim", lazy="selectin")  # type: ignore # noqa: F821
    payment: Mapped["PaymentRecord"] = relationship("PaymentRecord", lazy="selectin")  # type: ignore # noqa: F821
    handover: Mapped["HandoverRecord"] = relationship("HandoverRecord", lazy="selectin")  # type: ignore # noqa: F821
    raiser: Mapped["User"] = relationship("User", foreign_keys=[raised_by], lazy="selectin")  # type: ignore # noqa: F821
    assignee: Mapped["User"] = relationship("User", foreign_keys=[assigned_to], lazy="selectin")  # type: ignore # noqa: F821
