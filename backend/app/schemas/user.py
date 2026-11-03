"""
FindNest User Schemas.

Covers user profile representations, officer profile info, and update payloads.
"""

from __future__ import annotations

import uuid
from datetime import datetime, time
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.user import AccountStatus, UserRole


class UserProfileResponse(BaseModel):
    """User profile metadata response."""

    id: uuid.UUID
    bio: str | None = None
    address: str | None = None
    state: str | None = None
    district: str | None = None
    city: str | None = None
    trust_score: Decimal
    total_recoveries: int

    model_config = ConfigDict(from_attributes=True)


class SecurityOfficerProfileResponse(BaseModel):
    """Security officer profile information."""

    id: uuid.UUID
    badge_number: str
    organization_id: uuid.UUID | None = None
    is_available: bool
    working_hours_start: time | None = None
    working_hours_end: time | None = None
    max_active_cases: int
    current_active_cases: int
    is_verified: bool

    model_config = ConfigDict(from_attributes=True)


class UserResponse(BaseModel):
    """Comprehensive user account information for authenticated caller."""

    id: uuid.UUID
    email: EmailStr
    phone: str | None = None
    first_name: str
    last_name: str
    role: UserRole
    status: AccountStatus
    email_verified: bool
    phone_verified: bool
    avatar_url: str | None = None
    must_change_password: bool
    created_at: datetime
    profile: UserProfileResponse | None = None
    officer_profile: SecurityOfficerProfileResponse | None = None

    model_config = ConfigDict(from_attributes=True)


class UserUpdateRequest(BaseModel):
    """Update payload for user self-profile."""

    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    phone: str | None = Field(default=None, max_length=20)
    avatar_url: str | None = None
    bio: str | None = None
    address: str | None = None
    state: str | None = None
    district: str | None = None
    city: str | None = None
