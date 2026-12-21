"""
FindNest Report Schemas.

Covers Lost & Found report creation, modification, public/private item details,
photograph attachments, and filtered responses.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field

from app.models.report import ReportStatus, ReportType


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
    private_details: PrivateItemDetailCreate | None = None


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
