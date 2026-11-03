"""
FindNest Ownership Claim Schemas.

Covers claim submission, review evidence, verification Q&A, and dispute transitions.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from app.models.claim import ClaimStatus


class VerificationQuestionCreate(BaseModel):
    """Owner question to verify true ownership."""

    question_text: str = Field(min_length=5, max_length=500)
    display_order: int = 0


class VerificationQuestionResponse(BaseModel):
    """Owner verification question."""

    id: uuid.UUID
    report_id: uuid.UUID
    question_text: str
    display_order: int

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
    evidence: list[ClaimEvidenceResponse] = []
    answers: list[VerificationAnswerResponse] = []

    model_config = ConfigDict(from_attributes=True)
