"""
FindNest Private Messaging Schemas.

Covers one-to-one claim chat, messages, attachments, and privacy guarantees.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

from app.models.message import ConversationStatus, MessageType


class MessageAttachmentResponse(BaseModel):
    """Attachment on a chat message."""

    id: uuid.UUID
    file_url: str
    file_name: str
    content_type: str
    file_size: int

    model_config = ConfigDict(from_attributes=True)


class MessageCreate(BaseModel):
    """Send a new message in an active conversation."""

    content: str = Field(min_length=1, max_length=5000)
    message_type: MessageType = MessageType.TEXT
    attachment_ids: list[uuid.UUID] = []


class MessageResponse(BaseModel):
    """Message thread entry."""

    id: uuid.UUID
    conversation_id: uuid.UUID
    sender_id: uuid.UUID
    content: str
    message_type: MessageType
    is_read: bool
    read_at: datetime | None = None
    created_at: datetime
    attachments: list[MessageAttachmentResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class ConversationResponse(BaseModel):
    """Conversation summary and metadata."""

    id: uuid.UUID
    claim_id: uuid.UUID | None = None
    participant_1_id: uuid.UUID
    participant_2_id: uuid.UUID
    status: ConversationStatus
    last_message_at: datetime | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
