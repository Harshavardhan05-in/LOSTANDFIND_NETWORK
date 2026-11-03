"""
FindNest AI Match Schemas.

Represents similarity calculation evidence, sub-scores, and candidate matches.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict

from app.models.match import MatchStatus
from app.schemas.report import ReportResponse


class MatchEvidenceResponse(BaseModel):
    """Detailed evidence line for similarity score composition."""

    id: uuid.UUID
    evidence_type: str
    description: str
    score: Decimal
    details: dict | None = None

    model_config = ConfigDict(from_attributes=True)


class MatchResponse(BaseModel):
    """Potential Lost <-> Found match record with breakdown."""

    id: uuid.UUID
    lost_report_id: uuid.UUID
    found_report_id: uuid.UUID
    overall_confidence: Decimal
    image_similarity: Decimal | None = None
    text_similarity: Decimal | None = None
    location_similarity: Decimal | None = None
    time_similarity: Decimal | None = None
    status: MatchStatus
    match_rank: int | None = None
    processing_time_ms: int | None = None
    model_version: str | None = None
    created_at: datetime
    evidence: list[MatchEvidenceResponse] = []
    lost_report: ReportResponse | None = None
    found_report: ReportResponse | None = None

    model_config = ConfigDict(from_attributes=True)
