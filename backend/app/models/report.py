"""
FindNest Report Models.

Defines the Report, ReportPhotograph, and PrivateItemDetail models
along with ReportType and ReportStatus enumerations.
"""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class ReportType(str, enum.Enum):
    """Type of report: lost or found."""

    LOST = "lost"
    FOUND = "found"


class ReportStatus(str, enum.Enum):
    """Lifecycle status of a report."""

    SUBMITTED = "submitted"
    ACTIVE = "active"
    RECOVERY_IN_PROGRESS = "recovery_in_progress"
    RECOVERED = "recovered"
    RETURNED = "returned"
    EXPIRED = "expired"
    CANCELLED = "cancelled"
    CLOSED = "closed"


class Report(TimestampMixin, Base):
    """A lost or found item report submitted by a user."""

    __tablename__ = "reports"
    __table_args__ = (
        Index("ix_reports_user_id", "user_id"),
        Index("ix_reports_type", "type"),
        Index("ix_reports_status", "status"),
        Index("ix_reports_category_id", "category_id"),
        Index("ix_reports_state", "state"),
        Index("ix_reports_district", "district"),
        Index("ix_reports_event_date", "event_date"),
        Index("ix_reports_location", "latitude", "longitude"),
        Index("ix_reports_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    type: Mapped[ReportType] = mapped_column(nullable=False)
    status: Mapped[ReportStatus] = mapped_column(
        default=ReportStatus.SUBMITTED, nullable=False
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False
    )
    subcategory_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    item_name: Mapped[str] = mapped_column(String(255), nullable=False)
    brand: Mapped[str | None] = mapped_column(String(100), nullable=True)
    color: Mapped[str | None] = mapped_column(String(50), nullable=True)
    model_name: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    public_description: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    district: Mapped[str] = mapped_column(String(100), nullable=False)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    area: Mapped[str | None] = mapped_column(String(200), nullable=True)
    landmark: Mapped[str | None] = mapped_column(String(200), nullable=True)
    latitude: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 8), nullable=True
    )
    longitude: Mapped[Decimal | None] = mapped_column(
        Numeric(11, 8), nullable=True
    )
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    event_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    reward_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 2), default=Decimal("0"), nullable=True
    )
    reward_currency: Mapped[str] = mapped_column(
        String(10), default="INR", nullable=False
    )
    reporter_phone: Mapped[str | None] = mapped_column(
        String(25), nullable=True
    )
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_flagged: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    flag_reason: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )

    # Relationships
    user: Mapped[object] = relationship("User", back_populates="reports")
    category: Mapped[object] = relationship(
        "Category",
        back_populates="reports",
        foreign_keys=[category_id],
    )
    subcategory: Mapped[object | None] = relationship(
        "Category",
        foreign_keys=[subcategory_id],
    )
    photographs: Mapped[list[ReportPhotograph]] = relationship(
        "ReportPhotograph", back_populates="report", cascade="all, delete-orphan", lazy="selectin"
    )
    private_details: Mapped[PrivateItemDetail | None] = relationship(
        "PrivateItemDetail",
        back_populates="report",
        uselist=False,
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<Report(id={self.id}, type={self.type}, item={self.item_name})>"


class ReportPhotograph(Base):
    """A photograph attached to a report."""

    __tablename__ = "report_photographs"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), nullable=False
    )
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_url: Mapped[str] = mapped_column(String(500), nullable=False)
    thumbnail_url: Mapped[str | None] = mapped_column(
        String(500), nullable=True
    )
    order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_primary: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    content_type: Mapped[str] = mapped_column(String(50), nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    report: Mapped[Report] = relationship(
        "Report", back_populates="photographs"
    )

    def __repr__(self) -> str:
        return f"<ReportPhotograph(id={self.id}, report_id={self.report_id})>"


class PrivateItemDetail(TimestampMixin, Base):
    """Private/confidential details about a reported item (visible only to owner)."""

    __tablename__ = "private_item_details"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    unique_marks: Mapped[str | None] = mapped_column(Text, nullable=True)
    hidden_characteristics: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    contents_description: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    confidential_clues: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    # Relationships
    report: Mapped[Report] = relationship(
        "Report", back_populates="private_details"
    )

    def __repr__(self) -> str:
        return f"<PrivateItemDetail(id={self.id}, report_id={self.report_id})>"
