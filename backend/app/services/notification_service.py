"""
FindNest Notification Service.
"""

from __future__ import annotations

import math
import uuid
from datetime import datetime, timezone
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import DeliveryChannel, DeliveryStatus, Notification, NotificationType


class NotificationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_notification(
        self,
        user_id: uuid.UUID,
        title: str,
        message: str,
        notification_type: NotificationType = NotificationType.SYSTEM,
        delivery_channel: DeliveryChannel = DeliveryChannel.IN_APP,
        reference_type: str | None = None,
        reference_id: uuid.UUID | None = None,
        data: dict | None = None,
    ) -> Notification:
        """Create a persisted in-app notification."""
        notif = Notification(
            user_id=user_id,
            type=notification_type,
            title=title,
            message=message,
            delivery_channel=delivery_channel,
            delivery_status=DeliveryStatus.SENT,
            reference_type=reference_type,
            reference_id=reference_id,
            data=data or {},
            is_read=False,
        )
        self.db.add(notif)
        await self.db.commit()
        await self.db.refresh(notif)
        return notif

    async def list_notifications(
        self,
        user_id: uuid.UUID,
        is_read: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Notification], int]:
        """Fetch paginated notifications for user."""
        stmt = select(Notification).where(Notification.user_id == user_id)
        if is_read is not None:
            stmt = stmt.where(Notification.is_read == is_read)

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total_res = await self.db.execute(count_stmt)
        total = total_res.scalar_one()

        stmt = stmt.order_by(Notification.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
        res = await self.db.execute(stmt)
        items = list(res.scalars().all())

        return items, total

    async def mark_read(self, user_id: uuid.UUID, notification_id: uuid.UUID) -> bool:
        """Mark single notification as read."""
        res = await self.db.execute(
            select(Notification).where(Notification.id == notification_id, Notification.user_id == user_id)
        )
        notif = res.scalar_one_or_none()
        if notif:
            notif.is_read = True
            notif.read_at = datetime.now(timezone.utc)
            await self.db.commit()
            return True
        return False

    async def mark_all_read(self, user_id: uuid.UUID) -> int:
        """Mark all notifications as read."""
        res = await self.db.execute(
            select(Notification).where(Notification.user_id == user_id, Notification.is_read == False)
        )
        notifs = list(res.scalars().all())
        now = datetime.now(timezone.utc)
        for n in notifs:
            n.is_read = True
            n.read_at = now
        await self.db.commit()
        return len(notifs)

    async def notify_match(self, lost_user_id: uuid.UUID, found_user_id: uuid.UUID, match_id: uuid.UUID) -> None:
        """Send notifications to both parties on match discovery, preventing duplicates."""
        existing_stmt = select(Notification.user_id).where(
            Notification.reference_type == "match",
            Notification.reference_id == match_id,
        )
        existing_res = await self.db.execute(existing_stmt)
        notified_users = set(existing_res.scalars().all())

        if lost_user_id not in notified_users:
            await self.create_notification(
                user_id=lost_user_id,
                title="Potential Match Discovered!",
                message="FindNest AI found a high-confidence match for your lost item.",
                notification_type=NotificationType.MATCH_FOUND,
                reference_type="match",
                reference_id=match_id,
            )
        if found_user_id not in notified_users:
            await self.create_notification(
                user_id=found_user_id,
                title="Potential Owner Found!",
                message="An owner whose lost item closely matches your found report has been identified.",
                notification_type=NotificationType.MATCH_FOUND,
                reference_type="match",
                reference_id=match_id,
            )
