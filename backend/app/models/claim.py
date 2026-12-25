"""
FindNest Claim Models.

Defines the Claim, ClaimEvidence, VerificationQuestion, and
VerificationAnswer models along with ClaimStatus enumeration.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class ClaimStatus(str, enum.Enum):
    """Status of an ownership claim."""

    PENDING = "pending"
    UNDER_REVIEW = "under_review"
    MORE_EVIDENCE_REQUIRED = "more_evidence_required"
    APPROVED = "approved"
    REJECTED = "rejected"
    APPEALED = "appealed"
    RESOLVED = "resolved"
    CANCELLED = "cancelled"


class Claim(TimestampMixin, Base):
    """An ownership claim linking a claimant to a lost/found item match."""

    __tablename__ = "claims"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    match_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ai_matches.id", ondelete="SET NULL"), nullable=True
    )
    lost_report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), nullable=False
    )
    found_report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), nullable=False
    )
    claimant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[ClaimStatus] = mapped_column(
        default=ClaimStatus.PENDING, nullable=False
    )
    assigned_officer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    officer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    admin_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_suspicious: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    match: Mapped[object | None] = relationship("AIMatch")
    lost_report: Mapped[object] = relationship(
        "Report", foreign_keys=[lost_report_id]
    )
    found_report: Mapped[object] = relationship(
        "Report", foreign_keys=[found_report_id]
    )
    claimant: Mapped[object] = relationship(
        "User", foreign_keys=[claimant_id]
    )
    assigned_officer: Mapped[object | None] = relationship(
        "User", foreign_keys=[assigned_officer_id]
    )
    evidence: Mapped[list[ClaimEvidence]] = relationship(
        "ClaimEvidence", back_populates="claim", cascade="all, delete-orphan", lazy="selectin", uselist=True
    )
    answers: Mapped[list[VerificationAnswer]] = relationship(
        "VerificationAnswer", back_populates="claim", cascade="all, delete-orphan", lazy="selectin", uselist=True
    )
    appeals: Mapped[list[ClaimAppeal]] = relationship(
        "ClaimAppeal",
        back_populates="claim",
        cascade="all, delete-orphan",
        lazy="selectin",
        order_by="ClaimAppeal.submitted_at.desc()",
        uselist=True,
    )

    def __repr__(self) -> str:
        return f"<Claim(id={self.id}, status={self.status})>"


class ClaimEvidence(Base):
    """Evidence submitted to support an ownership claim."""

    __tablename__ = "claim_evidence"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    claim_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"), nullable=False
    )
    evidence_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # e.g. "receipt", "photo", "document", "answer"
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    file_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    claim: Mapped[Claim] = relationship("Claim", back_populates="evidence")

    def __repr__(self) -> str:
        return f"<ClaimEvidence(id={self.id}, type={self.evidence_type})>"


class VerificationQuestion(Base):
    """A question set by a report creator for claimant verification."""

    __tablename__ = "verification_questions"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), nullable=False
    )
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    display_order: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    source_template_key: Mapped[str | None] = mapped_column(
        String(100), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    report: Mapped[object] = relationship("Report")
    answers: Mapped[list] = relationship(
        "VerificationAnswer",
        back_populates="question",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<VerificationQuestion(id={self.id})>"


class VerificationAnswer(Base):
    """An answer submitted by a claimant to a verification question."""

    __tablename__ = "verification_answers"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("verification_questions.id", ondelete="CASCADE"),
        nullable=False,
    )
    claim_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"), nullable=False
    )
    answer_text: Mapped[str] = mapped_column(Text, nullable=False)
    is_correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    question: Mapped[VerificationQuestion] = relationship(
        "VerificationQuestion", back_populates="answers"
    )
    claim: Mapped[Claim] = relationship("Claim", back_populates="answers")
    reviewer: Mapped[object | None] = relationship(
        "User", foreign_keys=[reviewed_by]
    )

    def __repr__(self) -> str:
        return f"<VerificationAnswer(id={self.id}, correct={self.is_correct})>"


class AppealStatus(str, enum.Enum):
    """Lifecycle status of a claim appeal and second-level review."""

    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    UPHELD = "upheld"
    OVERTURNED = "overturned"


class ClaimAppeal(TimestampMixin, Base):
    """Preserves original rejection snapshot and tracks independent second-level appeal review."""

    __tablename__ = "claim_appeals"
    __table_args__ = (
        Index(
            "uq_claim_active_appeal",
            "claim_id",
            unique=True,
            postgresql_where=text("status IN ('submitted', 'under_review')"),
            sqlite_where=text("status IN ('submitted', 'under_review')"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    claim_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("claims.id", ondelete="CASCADE"), nullable=False, index=True
    )
    appellant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status: Mapped[AppealStatus] = mapped_column(
        String(30), default=AppealStatus.SUBMITTED, nullable=False, index=True
    )
    appeal_reason: Mapped[str] = mapped_column(Text, nullable=False)
    original_status: Mapped[str] = mapped_column(
        String(40), default=ClaimStatus.REJECTED.value, nullable=False
    )
    original_reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    original_rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    assigned_reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    decided_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    decision_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    assigned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    claim: Mapped[Claim] = relationship("Claim", back_populates="appeals")
    appellant: Mapped[object] = relationship("User", foreign_keys=[appellant_id])
    original_reviewer: Mapped[object | None] = relationship("User", foreign_keys=[original_reviewer_id])
    assigned_reviewer: Mapped[object | None] = relationship("User", foreign_keys=[assigned_reviewer_id])
    decided_by: Mapped[object | None] = relationship("User", foreign_keys=[decided_by_id])

    def __repr__(self) -> str:
        return f"<ClaimAppeal(id={self.id}, claim_id={self.claim_id}, status={self.status})>"
