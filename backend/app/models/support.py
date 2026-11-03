"""
FindNest Support Ticket Models.

Defines models for user support tickets, issue reporting, complaints,
and administrative response history.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class TicketCategory(str, enum.Enum):
    """Category of the support ticket or inquiry."""

    BUG_REPORT = "bug_report"
    FEATURE_REQUEST = "feature_request"
    ACCOUNT_ISSUE = "account_issue"
    PAYMENT_ISSUE = "payment_issue"
    COMPLAINT = "complaint"
    ABUSE_REPORT = "abuse_report"
    GENERAL_INQUIRY = "general_inquiry"
    FEEDBACK = "feedback"


class TicketStatus(str, enum.Enum):
    """Lifecycle status of a support ticket."""

    OPEN = "open"
    IN_PROGRESS = "in_progress"
    WAITING_ON_USER = "waiting_on_user"
    RESOLVED = "resolved"
    CLOSED = "closed"


class TicketPriority(str, enum.Enum):
    """Priority level of a support ticket."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class SupportTicket(TimestampMixin, Base):
    """Public and authenticated user support request ticket."""

    __tablename__ = "support_tickets"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(
        String(100), nullable=False
    )
    email: Mapped[str] = mapped_column(
        String(255), nullable=False, index=True
    )
    phone: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )
    subject: Mapped[str] = mapped_column(
        String(255), nullable=False
    )
    category: Mapped[TicketCategory] = mapped_column(
        String(30), default=TicketCategory.GENERAL_INQUIRY, nullable=False, index=True
    )
    description: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    status: Mapped[TicketStatus] = mapped_column(
        String(30), default=TicketStatus.OPEN, nullable=False, index=True
    )
    priority: Mapped[TicketPriority] = mapped_column(
        String(20), default=TicketPriority.MEDIUM, nullable=False
    )
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ticket_number: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False, index=True
    )
    attachment_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )

    # Relationships
    user: Mapped["User | None"] = relationship("User", foreign_keys=[user_id], lazy="selectin")  # type: ignore # noqa: F821
    assignee: Mapped["User | None"] = relationship("User", foreign_keys=[assigned_to], lazy="selectin")  # type: ignore # noqa: F821
    responses: Mapped[list["TicketResponse"]] = relationship(
        "TicketResponse", back_populates="ticket", cascade="all, delete-orphan", lazy="selectin"
    )


class TicketResponse(Base):
    """Response thread message on a support ticket."""

    __tablename__ = "ticket_responses"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    ticket_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("support_tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    responder_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    message: Mapped[str] = mapped_column(
        Text, nullable=False
    )
    is_internal: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    attachment_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationships
    ticket: Mapped[SupportTicket] = relationship(
        SupportTicket, back_populates="responses"
    )
    responder: Mapped["User | None"] = relationship("User", foreign_keys=[responder_id])  # type: ignore # noqa: F821
