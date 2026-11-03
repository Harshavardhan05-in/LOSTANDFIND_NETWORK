"""
FindNest Common Pydantic Schemas.

Defines generic pagination models, response wrappers, and status indicators.
"""

from __future__ import annotations

from typing import Generic, TypeVar
from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class PaginationParams(BaseModel):
    """Query parameters for paginated requests."""

    page: int = Field(default=1, ge=1, description="Page number, 1-indexed")
    page_size: int = Field(default=20, ge=1, le=100, description="Items per page")


class PaginatedResponse(BaseModel, Generic[T]):
    """Standardized envelope for paginated collections."""

    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int
    has_next: bool
    has_prev: bool

    model_config = ConfigDict(from_attributes=True)


class MessageResponse(BaseModel):
    """Simple status/acknowledgment response."""

    message: str
    success: bool = True
    data: dict | None = None


class ErrorResponse(BaseModel):
    """Standardized API error response format."""

    detail: str
    error_code: str | None = None
    validation_errors: list[dict] | None = None
