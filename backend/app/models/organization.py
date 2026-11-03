"""
FindNest Organization Model.

Defines the Organization model and associated enumerations.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class OrgType(str, enum.Enum):
    """Types of organizations that can register on FindNest."""

    COLLEGE = "college"
    MALL = "mall"
    COMPANY = "company"
    RAILWAY_STATION = "railway_station"
    AIRPORT = "airport"
    HOSPITAL = "hospital"
    OTHER = "other"


class OrgStatus(str, enum.Enum):
    """Approval status of an organization."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUSPENDED = "suspended"


class Organization(TimestampMixin, Base):
    """Represents an organization (college, mall, etc.) on the platform."""

    __tablename__ = "organizations"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[OrgType] = mapped_column(nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    district: Mapped[str | None] = mapped_column(String(100), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    contact_phone: Mapped[str | None] = mapped_column(
        String(20), nullable=True
    )
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[OrgStatus] = mapped_column(
        default=OrgStatus.PENDING, nullable=False
    )
    verified_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    officers: Mapped[list] = relationship(
        "SecurityOfficerProfile", back_populates="organization"
    )
    verifier: Mapped[object | None] = relationship(
        "User", foreign_keys=[verified_by]
    )

    def __repr__(self) -> str:
        return f"<Organization(id={self.id}, name={self.name}, type={self.type})>"
