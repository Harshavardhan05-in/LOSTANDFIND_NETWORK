"""
FindNest User Models.

Defines the User, UserProfile, and SecurityOfficerProfile models
along with their associated enumerations.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, time
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class UserRole(str, enum.Enum):
    """Enumeration of user roles in the system."""

    INDIVIDUAL = "individual"
    SECURITY_OFFICER = "security_officer"
    SUPER_ADMIN = "super_admin"


class AccountStatus(str, enum.Enum):
    """Enumeration of user account statuses."""

    ACTIVE = "active"
    SUSPENDED = "suspended"
    DEACTIVATED = "deactivated"
    DELETED = "deleted"


class User(TimestampMixin, Base):
    """Core user account model."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(
        String(255), unique=True, index=True, nullable=False
    )
    phone: Mapped[str | None] = mapped_column(
        String(20), unique=True, nullable=True
    )
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        default=UserRole.INDIVIDUAL, nullable=False
    )
    status: Mapped[AccountStatus] = mapped_column(
        default=AccountStatus.ACTIVE, nullable=False
    )
    email_verified: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    phone_verified: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    last_login: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    must_change_password: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    token_version: Mapped[int] = mapped_column(
        Integer, default=0, server_default="0", nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    profile: Mapped[UserProfile | None] = relationship(
        "UserProfile", back_populates="user", uselist=False, cascade="all, delete-orphan", lazy="selectin"
    )
    officer_profile: Mapped[SecurityOfficerProfile | None] = relationship(
        "SecurityOfficerProfile", back_populates="user", uselist=False, cascade="all, delete-orphan", lazy="selectin"
    )
    reports: Mapped[list] = relationship(
        "Report", back_populates="user", cascade="all, delete-orphan"
    )
    notifications: Mapped[list] = relationship(
        "Notification", back_populates="user", cascade="all, delete-orphan"
    )
    credit_account: Mapped[object | None] = relationship(
        "CreditAccount", back_populates="user", uselist=False, cascade="all, delete-orphan", lazy="selectin"
    )

    def __repr__(self) -> str:
        return f"<User(id={self.id}, email={self.email}, role={self.role})>"


class UserProfile(Base):
    """Extended user profile information."""

    __tablename__ = "user_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    district: Mapped[str | None] = mapped_column(String(100), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    latitude: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 8), nullable=True
    )
    longitude: Mapped[Decimal | None] = mapped_column(
        Numeric(11, 8), nullable=True
    )
    trust_score: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0"), nullable=False
    )
    total_recoveries: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    # Relationships
    user: Mapped[User] = relationship("User", back_populates="profile")

    def __repr__(self) -> str:
        return f"<UserProfile(id={self.id}, user_id={self.user_id})>"


class SecurityOfficerProfile(Base):
    """Profile data specific to security officers."""

    __tablename__ = "security_officer_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True
    )
    badge_number: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )
    is_available: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )
    working_hours_start: Mapped[time | None] = mapped_column(
        Time, nullable=True
    )
    working_hours_end: Mapped[time | None] = mapped_column(
        Time, nullable=True
    )
    max_active_cases: Mapped[int] = mapped_column(
        Integer, default=10, nullable=False
    )
    current_active_cases: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_verified: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    # Relationships
    user: Mapped[User] = relationship("User", back_populates="officer_profile")
    organization: Mapped[object | None] = relationship(
        "Organization", back_populates="officers"
    )

    def __repr__(self) -> str:
        return f"<SecurityOfficerProfile(id={self.id}, user_id={self.user_id})>"
