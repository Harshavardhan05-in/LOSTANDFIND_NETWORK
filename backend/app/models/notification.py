"""
FindNest Notification Model.

Defines the Notification model and associated enumerations for
notification type, delivery channel, and delivery status.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class NotificationType(str, enum.Enum):
    """Types of notifications in the system."""

    MATCH_FOUND = "match_found"
    NEW_MESSAGE = "new_message"
    CLAIM_SUBMITTED = "claim_submitted"
    CLAIM_UPDATED = "claim_updated"
    EVIDENCE_REQUESTED = "evidence_requested"
    HANDOVER_SCHEDULED = "handover_scheduled"
    RECOVERY_CONFIRMED = "recovery_confirmed"
    PAYMENT_UPDATE = "payment_update"
    OFFICER_ASSIGNED = "officer_assigned"
    REMINDER = "reminder"
    DISPUTE_OPENED = "dispute_opened"
    ACCOUNT_UPDATE = "account_update"
    SYSTEM = "system"


class DeliveryChannel(str, enum.Enum):
    """Channel through which a notification is delivered."""

    IN_APP = "in_app"
    EMAIL = "email"
    SMS = "sms"


class DeliveryStatus(str, enum.Enum):
    """Delivery status of a notification."""

    PENDING = "pending"
    SENT = "sent"
    DELIVERED = "delivered"
    FAILED = "failed"
    READ = "read"


class Notification(Base):
    """A notification sent to a user."""

    __tablename__ = "notifications"
    __table_args__ = (
        Index(
            "ix_notifications_user_read_created",
            "user_id",
            "is_read",
            "created_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    type: Mapped[NotificationType] = mapped_column(nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_read: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    read_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    delivery_channel: Mapped[DeliveryChannel] = mapped_column(
        default=DeliveryChannel.IN_APP, nullable=False
    )
    delivery_status: Mapped[DeliveryStatus] = mapped_column(
        default=DeliveryStatus.PENDING, nullable=False
    )
    retry_count: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    reference_type: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )
    reference_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    user: Mapped[object] = relationship("User", back_populates="notifications")

    def __repr__(self) -> str:
        return f"<Notification(id={self.id}, type={self.type})>"
