"""
FindNest Ownership Claim Schemas.

Covers claim submission, review evidence, verification Q&A, and dispute transitions.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from pydantic import BaseModel, ConfigDict, Field

from app.models.claim import AppealStatus, ClaimStatus
from app.models.report import ReportStatus, ReportType
from app.schemas.report import PrivateItemDetailResponse, ReportPhotoResponse


class VerificationQuestionCreate(BaseModel):
    """Owner question to verify true ownership."""

    question_text: str = Field(min_length=5, max_length=500)
    display_order: int = 0


class VerificationQuestionTemplateResponse(BaseModel):
    """Reusable category-aware verification question template (no expected answers)."""

    key: str
    category_key: str
    question_text: str
    display_order: int


class VerificationQuestionUpdate(BaseModel):
    """Payload for a found-report owner to update or deactivate a question."""

    question_text: str | None = Field(default=None, min_length=5, max_length=500)
    is_active: bool | None = None
    display_order: int | None = None


class VerificationQuestionResponse(BaseModel):
    """Owner verification question."""

    id: uuid.UUID
    report_id: uuid.UUID
    question_text: str
    display_order: int
    is_active: bool = True
    source_template_key: str | None = None

    model_config = ConfigDict(from_attributes=True)


class VerificationAnswerCreate(BaseModel):
    """Claimant response to a verification challenge."""

    question_id: uuid.UUID
    answer_text: str = Field(min_length=1)


class VerificationAnswerResponse(BaseModel):
    """Submitted verification answer."""

    id: uuid.UUID
    question_id: uuid.UUID
    claim_id: uuid.UUID
    question_text: str | None = None
    answer_text: str
    is_correct: bool | None = None
    submitted_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ClaimEvidenceCreate(BaseModel):
    """Supporting proof uploaded by claimant (receipts, serials, photos)."""

    evidence_type: str = Field(description="receipt, invoice, serial_number, photo, affidavit")
    file_path: str | None = None
    file_url: str | None = None
    description: str | None = None


class ClaimEvidenceResponse(BaseModel):
    """Stored claim proof item."""

    id: uuid.UUID
    claim_id: uuid.UUID
    evidence_type: str
    file_url: str | None = None
    description: str | None = None
    submitted_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ClaimCreate(BaseModel):
    """Initiate an ownership claim on a found report."""

    lost_report_id: uuid.UUID
    found_report_id: uuid.UUID
    match_id: uuid.UUID | None = None
    evidence: list[ClaimEvidenceCreate] = []
    answers: list[VerificationAnswerCreate] = []


class ClaimUpdate(BaseModel):
    """Officer or Admin status decision on a claim."""

    status: ClaimStatus
    officer_notes: str | None = None
    admin_notes: str | None = None
    rejection_reason: str | None = None
    is_suspicious: bool | None = None


class ClaimReportSummary(BaseModel):
    """Authorized report summary attached to a claim for verification review."""

    id: uuid.UUID
    type: ReportType
    status: ReportStatus
    item_name: str
    brand: str | None = None
    color: str | None = None
    model_name: str | None = None
    description: str
    state: str
    district: str
    city: str | None = None
    area: str | None = None
    landmark: str | None = None
    event_date: date
    photographs: list[ReportPhotoResponse] = Field(default_factory=list)
    private_details: PrivateItemDetailResponse | None = None
    reporter_phone: str | None = None

    model_config = ConfigDict(from_attributes=True)


class ReporterContactResponse(BaseModel):
    """Found-reporter mobile number revealed strictly after Security Officer claim approval."""

    claim_id: uuid.UUID
    report_id: uuid.UUID
    reporter_name: str
    reporter_phone: str | None = None
    approved_at: datetime | None = None


class ClaimAppealResponse(BaseModel):
    """Appeal record preserving original rejection and independent second-level review."""

    id: uuid.UUID
    claim_id: uuid.UUID
    appellant_id: uuid.UUID
    status: AppealStatus
    appeal_reason: str | None = None
    original_status: str
    original_reviewer_id: uuid.UUID | None = None
    original_rejection_reason: str | None = None
    original_reviewed_at: datetime | None = None
    assigned_reviewer_id: uuid.UUID | None = None
    decided_by_id: uuid.UUID | None = None
    decision_reason: str | None = None
    decision_notes: str | None = None
    submitted_at: datetime
    assigned_at: datetime | None = None
    decided_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class AppealReassignRequest(BaseModel):
    """Payload to assign or reassign an appeal to an independent reviewer."""

    reviewer_id: uuid.UUID
    notes: str | None = Field(default=None, max_length=1000)


class AppealReviewRequest(BaseModel):
    """Second-level appeal decision payload (reason mandatory)."""

    decision: str = Field(description="'upheld' or 'overturned'")
    decision_reason: str = Field(min_length=5, max_length=2000)
    decision_notes: str | None = Field(default=None, max_length=2000)


class ClaimHistoryEntryResponse(BaseModel):
    """Immutable, role-redacted verification history timeline entry."""

    id: uuid.UUID
    action: str
    label: str
    actor_label: str
    actor_id: uuid.UUID | None = None
    old_status: str | None = None
    new_status: str | None = None
    reason: str | None = None
    metadata: dict | None = None
    created_at: datetime


class ClaimResponse(BaseModel):
    """Ownership claim details and verification progress."""

    id: uuid.UUID
    lost_report_id: uuid.UUID
    found_report_id: uuid.UUID
    claimant_id: uuid.UUID
    match_id: uuid.UUID | None = None
    status: ClaimStatus
    assigned_officer_id: uuid.UUID | None = None
    officer_notes: str | None = None
    admin_notes: str | None = None
    rejection_reason: str | None = None
    is_suspicious: bool
    submitted_at: datetime
    reviewed_at: datetime | None = None
    resolved_at: datetime | None = None
    item_title: str | None = None
    handover_code: str | None = None
    can_appeal: bool = False
    evidence: list[ClaimEvidenceResponse] = []
    answers: list[VerificationAnswerResponse] = []
    appeals: list[ClaimAppealResponse] = []
    lost_report: ClaimReportSummary | None = None
    found_report: ClaimReportSummary | None = None
    reporter_contact: ReporterContactResponse | None = None

    model_config = ConfigDict(from_attributes=True)
