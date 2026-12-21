"""
FindNest Report Schemas.

Covers Lost & Found report creation, modification, public/private item details,
photograph attachments, and filtered responses.
"""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime, time
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.report import ReportStatus, ReportType


def normalize_reporter_phone(raw: str | None) -> str | None:
    """Validate and normalize Indian mobile numbers and extensible E.164 phone numbers."""
    if raw is None:
        return None
    cleaned = re.sub(r"[\s\-\(\)]+", "", raw.strip())
    if not cleaned:
        return None

    # Accept 10-digit Indian mobile starting with 6-9, optional 0 or +91/91 prefix
    if re.fullmatch(r"0?[6-9]\d{9}", cleaned):
        digits = cleaned[-10:]
        return f"+91{digits}"
    if re.fullmatch(r"(?:\+?91)[6-9]\d{9}", cleaned):
        digits = cleaned[-10:]
        return f"+91{digits}"
    # Extensible international E.164 format (+<country><number>, 8..15 total digits)
    if re.fullmatch(r"\+[1-9]\d{7,14}", cleaned):
        return cleaned

    raise ValueError(
        "Please enter a valid 10-digit Indian mobile number (e.g. +91 9876543210) or international E.164 number."
    )


class ReportPhotoResponse(BaseModel):
    """Report photograph metadata."""

    id: uuid.UUID
    file_path: str
    file_url: str
    thumbnail_url: str | None = None
    order: int
    is_primary: bool

    model_config = ConfigDict(from_attributes=True)


class PrivateItemDetailCreate(BaseModel):
    """Confidential ownership verification markers."""

    unique_marks: str | None = None
    hidden_characteristics: str | None = None
    contents_description: str | None = None
    confidential_clues: str | None = None


class PrivateItemDetailResponse(PrivateItemDetailCreate):
    """Confidential verification clues returned only to authorized parties."""

    id: uuid.UUID
    report_id: uuid.UUID

    model_config = ConfigDict(from_attributes=True)


class ReportCreate(BaseModel):
    """Payload for submitting a Lost or Found item report."""

    type: ReportType
    category_id: uuid.UUID
    subcategory_id: uuid.UUID | None = None
    item_name: str = Field(min_length=2, max_length=200)
    brand: str | None = Field(default=None, max_length=100)
    color: str | None = Field(default=None, max_length=50)
    model_name: str | None = Field(default=None, max_length=100)
    description: str = Field(min_length=10)
    public_description: str | None = None
    state: str = Field(default="Telangana", max_length=50)
    district: str = Field(default="Hyderabad", max_length=100)
    city: str | None = Field(default=None, max_length=100)
    area: str | None = Field(default=None, max_length=150)
    landmark: str | None = Field(default=None, max_length=150)
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    event_date: date
    event_time: time | None = None
    reward_amount: Decimal = Field(default=Decimal(0), ge=0)
    reward_currency: str = Field(default="INR")
    reporter_phone: str | None = Field(default=None, max_length=25)
    private_details: PrivateItemDetailCreate | None = None

    @field_validator("reporter_phone")
    @classmethod
    def validate_reporter_phone(cls, v: str | None) -> str | None:
        return normalize_reporter_phone(v)


class ReportUpdate(BaseModel):
    """Payload for updating an existing active report."""

    item_name: str | None = Field(default=None, min_length=2, max_length=200)
    brand: str | None = None
    color: str | None = None
    model_name: str | None = None
    description: str | None = None
    public_description: str | None = None
    state: str | None = None
    district: str | None = None
    city: str | None = None
    area: str | None = None
    landmark: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    reward_amount: Decimal | None = None
    reporter_phone: str | None = Field(default=None, max_length=25)
    private_details: PrivateItemDetailCreate | None = None

    @field_validator("reporter_phone")
    @classmethod
    def validate_reporter_phone(cls, v: str | None) -> str | None:
        return normalize_reporter_phone(v)


class ReportContactResponse(BaseModel):
    """Owner/staff-only response for viewing a found report's private contact number."""

    report_id: uuid.UUID
    reporter_phone: str | None = None


class ReportResponse(BaseModel):
    """Full Lost/Found report payload with photos and authorized details."""

    id: uuid.UUID
    user_id: uuid.UUID
    type: ReportType
    status: ReportStatus
    category_id: uuid.UUID
    subcategory_id: uuid.UUID | None = None
    item_name: str
    brand: str | None = None
    color: str | None = None
    model_name: str | None = None
    description: str
    public_description: str | None = None
    state: str
    district: str
    city: str | None = None
    area: str | None = None
    landmark: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    event_date: date
    event_time: time | None = None
    reward_amount: Decimal
    reward_currency: str
    expires_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    photographs: list[ReportPhotoResponse] = Field(default_factory=list)
    private_details: PrivateItemDetailResponse | None = None
    similarity_score: float | None = None

    model_config = ConfigDict(from_attributes=True)
