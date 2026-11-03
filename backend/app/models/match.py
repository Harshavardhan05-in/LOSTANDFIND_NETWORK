"""
FindNest Match Models.

Defines the AIMatch, MatchEvidence, ImageEmbedding, and TextEmbedding
models along with the MatchStatus enumeration.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class MatchStatus(str, enum.Enum):
    """Status of an AI-generated match between reports."""

    PENDING = "pending"
    NOTIFIED = "notified"
    VIEWED = "viewed"
    CLAIMED = "claimed"
    DISMISSED = "dismissed"
    EXPIRED = "expired"


class AIMatch(Base):
    """An AI-generated match between a lost report and a found report."""

    __tablename__ = "ai_matches"
    __table_args__ = (
        UniqueConstraint(
            "lost_report_id", "found_report_id", name="uq_ai_match_reports"
        ),
        Index("ix_ai_matches_confidence", "overall_confidence"),
        Index("ix_ai_matches_status", "status"),
        Index("ix_ai_matches_created_at", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    lost_report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), nullable=False
    )
    found_report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), nullable=False
    )
    overall_confidence: Mapped[Decimal] = mapped_column(
        Numeric(5, 4), nullable=False
    )
    image_similarity: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 4), nullable=True
    )
    text_similarity: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 4), nullable=True
    )
    location_similarity: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 4), nullable=True
    )
    time_similarity: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 4), nullable=True
    )
    status: Mapped[MatchStatus] = mapped_column(
        default=MatchStatus.PENDING, nullable=False
    )
    match_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    processing_time_ms: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    model_version: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    lost_report: Mapped["Report"] = relationship(
        "Report", foreign_keys=[lost_report_id], lazy="selectin"
    )
    found_report: Mapped["Report"] = relationship(
        "Report", foreign_keys=[found_report_id], lazy="selectin"
    )
    evidence: Mapped[list[MatchEvidence]] = relationship(
        "MatchEvidence", back_populates="match", cascade="all, delete-orphan", lazy="selectin", uselist=True
    )

    def __repr__(self) -> str:
        return (
            f"<AIMatch(id={self.id}, confidence={self.overall_confidence}, "
            f"status={self.status})>"
        )


class MatchEvidence(Base):
    """Supporting evidence for a specific match."""

    __tablename__ = "match_evidence"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    match_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ai_matches.id", ondelete="CASCADE"), nullable=False
    )
    evidence_type: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    score: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    match: Mapped[AIMatch] = relationship(
        "AIMatch", back_populates="evidence"
    )

    def __repr__(self) -> str:
        return f"<MatchEvidence(id={self.id}, type={self.evidence_type})>"


class ImageEmbedding(Base):
    """Vector embedding for a report photograph, used in similarity search."""

    __tablename__ = "image_embeddings"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    photograph_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("report_photographs.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    embedding_data: Mapped[bytes] = mapped_column(
        LargeBinary, nullable=False
    )
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    dimensions: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    photograph: Mapped[object] = relationship("ReportPhotograph")

    def __repr__(self) -> str:
        return f"<ImageEmbedding(id={self.id}, model={self.model_name})>"


class TextEmbedding(Base):
    """Vector embedding for report text fields, used in similarity search."""

    __tablename__ = "text_embeddings"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    report_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), nullable=False
    )
    embedding_data: Mapped[bytes] = mapped_column(
        LargeBinary, nullable=False
    )
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    field_source: Mapped[str] = mapped_column(String(50), nullable=False)
    dimensions: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    report: Mapped[object] = relationship("Report")

    def __repr__(self) -> str:
        return f"<TextEmbedding(id={self.id}, field={self.field_source})>"
