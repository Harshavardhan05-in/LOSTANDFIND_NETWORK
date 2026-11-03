"""
FindNest Notification Schemas.

Covers system, email, and in-app notifications with delivery telemetry.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from pydantic import BaseModel, ConfigDict

from app.models.notification import DeliveryChannel, DeliveryStatus, NotificationType


class NotificationResponse(BaseModel):
    """Notification payload delivered to client."""

    id: uuid.UUID
    user_id: uuid.UUID
    type: NotificationType
    title: str
    message: str
    data: dict | None = None
    is_read: bool
    read_at: datetime | None = None
    delivery_channel: DeliveryChannel
    delivery_status: DeliveryStatus
    reference_type: str | None = None
    reference_id: uuid.UUID | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
