"""
FindNest Search History & Saved Searches Models.

Stores recent discovery queries, visual search telemetry, and saved alert preferences.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class SearchHistory(Base):
    """User search history for analytics, repeat searches, and query suggestions."""

    __tablename__ = "search_history"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    query: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    filters: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )
    results_count: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )
    search_type: Mapped[str] = mapped_column(
        String(30), default="text", nullable=False
    )  # text, semantic, visual
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    # Relationships
    user: Mapped["User | None"] = relationship("User")  # type: ignore # noqa: F821


class SavedSearch(Base):
    """Saved search queries with automatic alert preferences."""

    __tablename__ = "saved_searches"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(
        String(100), nullable=False
    )
    query: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    filters: Mapped[dict | None] = mapped_column(
        JSON, nullable=True
    )
    notify_on_match: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationships
    user: Mapped["User"] = relationship("User")  # type: ignore # noqa: F821
