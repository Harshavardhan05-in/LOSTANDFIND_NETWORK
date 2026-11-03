"""
FindNest Handover and Recovery Schemas.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, time
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field

from app.models.dispute import DisputeStatus, DisputeType
from app.models.handover import HandoverMethod, HandoverStatus


class HandoverScheduleCreate(BaseModel):
    """Schema for scheduling a handover."""

    claim_id: uuid.UUID
    method: HandoverMethod = HandoverMethod.DIRECT_USER
    scheduled_date: date | None = None
    scheduled_time: time | None = None
    location_description: str | None = Field(None, max_length=1000)
    location_lat: Decimal | None = None
    location_lon: Decimal | None = None
    notes: str | None = Field(None, max_length=1000)


class HandoverConfirmRequest(BaseModel):
    """Schema for confirming a handover by a participant."""

    notes: str | None = Field(None, max_length=500)


class HandoverDisputeCreate(BaseModel):
    """Schema for raising a dispute during handover."""

    description: str = Field(..., min_length=10, max_length=2000)
    evidence_json: dict | None = None


class HandoverResponse(BaseModel):
    """Schema for returning handover record details."""

    id: uuid.UUID
    claim_id: uuid.UUID
    method: HandoverMethod
    status: HandoverStatus
    scheduled_date: date | None = None
    scheduled_time: time | None = None
    location_description: str | None = None
    location_lat: Decimal | None = None
    location_lon: Decimal | None = None
    owner_confirmed: bool
    finder_confirmed: bool
    officer_id: uuid.UUID | None = None
    notes: str | None = None
    completed_at: datetime | None = None
    cancelled_reason: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RecoveryRecordResponse(BaseModel):
    """Schema for returning recovery record details."""

    id: uuid.UUID
    lost_report_id: uuid.UUID
    found_report_id: uuid.UUID
    claim_id: uuid.UUID
    handover_id: uuid.UUID
    recovery_notes: str | None = None
    recovered_at: datetime
    verified_by: uuid.UUID | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DisputeResponse(BaseModel):
    """Schema for dispute responses."""

    id: uuid.UUID
    claim_id: uuid.UUID | None = None
    payment_id: uuid.UUID | None = None
    handover_id: uuid.UUID | None = None
    raised_by: uuid.UUID
    assigned_to: uuid.UUID | None = None
    type: str
    description: str
    status: str
    resolution: str | None = None
    resolved_at: datetime | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
