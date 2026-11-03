"""
FindNest Support Ticket Schemas.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.support import TicketCategory, TicketPriority, TicketStatus


class TicketCreate(BaseModel):
    """Schema for submitting a support ticket."""

    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    phone: str | None = Field(None, max_length=20)
    subject: str = Field(..., min_length=5, max_length=255)
    category: TicketCategory = TicketCategory.GENERAL_INQUIRY
    description: str = Field(..., min_length=10, max_length=5000)
    priority: TicketPriority = TicketPriority.MEDIUM


class TicketResponseCreate(BaseModel):
    """Schema for responding to a ticket."""

    message: str = Field(..., min_length=1, max_length=5000)
    is_internal: bool = False


class TicketUpdate(BaseModel):
    """Schema for updating ticket status or assignment."""

    status: TicketStatus | None = None
    priority: TicketPriority | None = None
    assigned_to: uuid.UUID | None = None


class TicketResponseSchema(BaseModel):
    """Schema for a message in a ticket thread."""

    id: uuid.UUID
    ticket_id: uuid.UUID
    responder_id: uuid.UUID | None = None
    message: str
    is_internal: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SupportTicketResponse(BaseModel):
    """Schema for returning support ticket details."""

    id: uuid.UUID
    user_id: uuid.UUID | None = None
    ticket_number: str
    name: str
    email: str
    phone: str | None = None
    subject: str
    category: str
    description: str
    status: str
    priority: str
    assigned_to: uuid.UUID | None = None
    created_at: datetime
    updated_at: datetime
    responses: list[TicketResponseSchema] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)
