"""
FindNest Background Job Models.

Tracks asynchronous task execution, state, retries, dead letters, and worker health.
"""

from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class JobType(str, enum.Enum):
    """Types of background asynchronous tasks."""

    AI_MATCHING = "ai_matching"
    NOTIFICATION_SEND = "notification_send"
    REPORT_EXPIRY = "report_expiry"
    PAYMENT_SETTLEMENT = "payment_settlement"
    DUPLICATE_DETECTION = "duplicate_detection"
    IMAGE_EMBEDDING = "image_embedding"
    TEXT_EMBEDDING = "text_embedding"
    CLEANUP = "cleanup"


class JobStatus(str, enum.Enum):
    """Lifecycle status of a background job."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"
    DEAD = "dead"


class BackgroundJob(Base):
    """Asynchronous job record with status, retry metrics, and execution output."""

    __tablename__ = "background_jobs"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    job_type: Mapped[JobType] = mapped_column(
        String(50), nullable=False, index=True
    )
    status: Mapped[JobStatus] = mapped_column(
        String(30), default=JobStatus.PENDING, nullable=False, index=True
    )
    payload: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )
    result: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )
    error: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )
    attempts: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    max_attempts: Mapped[int] = mapped_column(
        Integer, default=3, nullable=False
    )
    scheduled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    worker_id: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
