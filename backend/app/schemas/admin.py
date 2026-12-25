"""
FindNest Super Admin & Security Officer Schemas.

Covers platform metrics, user administration, override actions, audit inspection,
dispute resolution, and officer duty telemetry.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field

from app.models.user import AccountStatus, UserRole


class DashboardStatsResponse(BaseModel):
    """Real-time platform metrics for Super Admin dashboard."""

    total_users: int
    active_users: int
    suspended_users: int
    total_lost_reports: int
    total_found_reports: int
    active_reports: int
    ai_matches_generated: int
    successful_recoveries: int
    pending_claims: int
    disputed_cases: int
    active_security_officers: int
    credits_issued_total: Decimal
    rewards_paid_total: Decimal

    model_config = ConfigDict(from_attributes=True)


class AdminUserUpdate(BaseModel):
    """Payload to alter user role, status, or verification."""

    role: UserRole | None = None
    status: AccountStatus | None = None
    email_verified: bool | None = None
    phone_verified: bool | None = None
    reason: str


class AdminActionRequest(BaseModel):
    """Generic administrative action with mandatory audit reason."""

    reason: str
    action_type: str
    target_id: uuid.UUID
    metadata: dict | None = None


class AuditLogResponse(BaseModel):
    """Audit log inspection record with actor identity, outcome, correlation ID, and hash chain."""

    id: uuid.UUID
    user_id: uuid.UUID | None = None
    actor_email: str | None = None
    actor_name: str | None = None
    actor_role: str | None = None
    action: str
    resource_type: str
    resource_id: uuid.UUID | None = None
    entity_label: str | None = None
    outcome: str = "SUCCESS"
    request_id: str | None = None
    old_values: dict | None = None
    new_values: dict | None = None
    ip_address: str | None = None
    user_agent: str | None = None
    reason: str | None = None
    prev_hash: str | None = None
    entry_hash: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AuditReasonRequest(BaseModel):
    """Mandatory reason payload for sensitive administrative actions."""

    reason: str = Field(..., min_length=5, max_length=1000)


class AdminDeleteRequest(BaseModel):
    """Payload for recoverable or permanent record/user deletion."""

    reason: str = Field(..., min_length=5, max_length=1000)
    permanent: bool = False
    force: bool = False
    confirm_super_admin_delete: bool = False


class AdminBulkDeleteRequest(BaseModel):
    """Explicitly confirmed bulk deletion request across selected record IDs."""

    record_ids: list[uuid.UUID] = Field(..., min_length=1, max_length=50)
    reason: str = Field(..., min_length=5, max_length=1000)
    permanent: bool = False
    force: bool = False
    confirm: bool = False


class AdminRestoreRequest(BaseModel):
    """Optional reason when restoring a soft-deleted record or account."""

    reason: str = Field(default="Restored by Super Admin", min_length=3, max_length=1000)


class AdminPermanentDeleteRequest(BaseModel):
    """Explicitly confirmed permanent purge of a recoverable archive record."""

    reason: str = Field(..., min_length=5, max_length=1000)
    confirm_permanent: bool = False


class OfficerAssignmentResponse(BaseModel):
    """Officer case assignment schema."""

    id: uuid.UUID
    officer_id: uuid.UUID
    claim_id: uuid.UUID
    assigned_by: uuid.UUID | None = None
    status: str
    assigned_at: datetime
    accepted_at: datetime | None = None
    completed_at: datetime | None = None
    notes: str | None = None

    model_config = ConfigDict(from_attributes=True)


class OfficerDutyUpdate(BaseModel):
    """Update officer availability and jurisdiction."""

    is_available: bool | None = None
    badge_number: str | None = None
    department: str | None = None
    assigned_district: str | None = None


class DisputeResolutionRequest(BaseModel):
    """Payload to resolve a dispute with reasoning."""

    resolution: str = Field(..., min_length=10, max_length=2000)
    status: str = Field("resolved", description="'resolved' or 'closed'")


class OfficerCreateRequest(BaseModel):
    """Payload for Super Admin to accredit and add a new Security Officer."""

    email: str
    password: str = Field(..., min_length=8)
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    phone: str | None = None
    badge_number: str | None = None
    station: str = Field(..., min_length=2, max_length=255)
    district: str = Field("Hyderabad", max_length=100)
    state: str = Field("Telangana", max_length=100)
    organization_id: uuid.UUID | None = None


class OfficerUpdateRequest(BaseModel):
    """Payload to update an accredited Security Officer."""

    badge_number: str | None = None
    station: str | None = None
    district: str | None = None
    state: str | None = None
    phone: str | None = None
    is_available: bool | None = None
    status: AccountStatus | None = None
    max_active_cases: int | None = None


class OfficerDetailResponse(BaseModel):
    """Full detail of an accredited Security Officer."""

    id: uuid.UUID
    name: str
    first_name: str
    last_name: str
    email: str
    phone: str | None = None
    badge_number: str
    station: str
    district: str
    state: str
    status: str
    is_available: bool
    active_cases: int = 0
    total_clearances: int = 0
    joined_date: str

    model_config = ConfigDict(from_attributes=True)


class PlatformSettingsSchema(BaseModel):
    """Runtime AI weights and platform policies."""

    vision_weight: float = Field(0.40, ge=0.0, le=1.0)
    text_weight: float = Field(0.30, ge=0.0, le=1.0)
    geo_weight: float = Field(0.15, ge=0.0, le=1.0)
    time_weight: float = Field(0.15, ge=0.0, le=1.0)
    alert_threshold: float = Field(0.60, ge=0.1, le=1.0)
    officer_radius_km: int = Field(15, ge=1, le=200)
    escrow_fee_percent: float = Field(0.0, ge=0.0, le=20.0)


class OrganizationCreate(BaseModel):
    """Payload to create an organization."""

    name: str = Field(..., min_length=2, max_length=255)
    type: str = Field(..., description="college, mall, company, railway_station, airport, hospital, other")
    description: str | None = None
    address: str | None = None
    state: str | None = "Telangana"
    district: str | None = "Hyderabad"
    city: str | None = None
    contact_email: str | None = None
    contact_phone: str | None = None


class OrganizationUpdate(BaseModel):
    """Payload to update an organization."""

    name: str | None = None
    type: str | None = None
    description: str | None = None
    address: str | None = None
    state: str | None = None
    district: str | None = None
    city: str | None = None
    contact_email: str | None = None
    contact_phone: str | None = None
    status: str | None = None


class OrganizationResponse(BaseModel):
    """Organization model response."""

    id: uuid.UUID
    name: str
    type: str
    description: str | None = None
    address: str | None = None
    state: str | None = None
    district: str | None = None
    city: str | None = None
    contact_email: str | None = None
    contact_phone: str | None = None
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

