"""
FindNest Payment Models.

Defines models for monetary reward payments, escrow/authorization records,
and refund transactions.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    DateTime,
    ForeignKey,
    JSON,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class PaymentStatus(str, enum.Enum):
    """Status lifecycle of a payment transaction."""

    CREATED = "created"
    AUTHORIZED = "authorized"
    CAPTURED = "captured"
    SETTLED = "settled"
    FAILED = "failed"
    REFUNDED = "refunded"
    PARTIALLY_REFUNDED = "partially_refunded"
    CANCELLED = "cancelled"
    DISPUTED = "disputed"


class PaymentRecord(TimestampMixin, Base):
    """Payment transaction associated with lost item recovery reward."""

    __tablename__ = "payment_records"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    claim_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"), nullable=False, index=True
    )
    payer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    payee_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False
    )
    currency: Mapped[str] = mapped_column(
        String(10), default="INR", nullable=False
    )
    status: Mapped[PaymentStatus] = mapped_column(
        String(30), default=PaymentStatus.CREATED, nullable=False, index=True
    )
    payment_gateway: Mapped[str] = mapped_column(
        String(50), default="razorpay", nullable=False
    )
    gateway_order_id: Mapped[str | None] = mapped_column(
        String(100), unique=True, nullable=True, index=True
    )
    gateway_payment_id: Mapped[str | None] = mapped_column(
        String(100), unique=True, nullable=True, index=True
    )
    gateway_signature: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    idempotency_key: Mapped[str] = mapped_column(
        String(100), unique=True, nullable=False, index=True
    )
    metadata_json: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )
    failure_reason: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    # Relationships
    claim: Mapped["Claim"] = relationship("Claim", lazy="selectin")  # type: ignore # noqa: F821
    payer: Mapped["User"] = relationship("User", foreign_keys=[payer_id], lazy="selectin")  # type: ignore # noqa: F821
    payee: Mapped["User"] = relationship("User", foreign_keys=[payee_id], lazy="selectin")  # type: ignore # noqa: F821
    refunds: Mapped[list["Refund"]] = relationship(
        "Refund", back_populates="payment", cascade="all, delete-orphan", lazy="selectin"
    )


class Refund(Base):
    """Refund record associated with a failed, disputed or cancelled payment."""

    __tablename__ = "refunds"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    payment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("payment_records.id", ondelete="CASCADE"), nullable=False, index=True
    )
    amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False
    )
    reason: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(30), default="pending", nullable=False
    )
    gateway_refund_id: Mapped[str | None] = mapped_column(
        String(100), unique=True, nullable=True, index=True
    )
    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, nullable=False
    )

    # Relationships
    payment: Mapped[PaymentRecord] = relationship(
        PaymentRecord, back_populates="refunds"
    )
