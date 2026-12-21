"""
FindNest Private Messaging Service.

Handles secure one-to-one messaging between verified claimants and finders,
attachment records, read telemetry, and access restrictions.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.models.claim import Claim
from app.models.message import (
    Conversation,
    ConversationStatus,
    Message,
    MessageAttachment,
    MessageType,
)
from app.models.user import User, UserRole
from app.schemas.message import MessageCreate


class MessageService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_conversations(
        self,
        user_id: uuid.UUID,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Conversation], int]:
        """List active conversations where user is a participant."""
        query = select(Conversation).where(
            or_(
                Conversation.participant_1_id == user_id,
                Conversation.participant_2_id == user_id,
            )
        )

        count_query = select(func.count()).select_from(query.subquery())
        total_res = await self.db.execute(count_query)
        total = total_res.scalar_one()

        query = query.order_by(Conversation.last_message_at.desc().nullslast()).offset((page - 1) * page_size).limit(page_size)
        items_res = await self.db.execute(query)
        items = list(items_res.scalars().all())

        return items, total

    async def list_messages(
        self,
        conversation_id: uuid.UUID,
        user: User,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[Message], int]:
        """Retrieve message history for an authorized conversation."""
        conv_stmt = select(Conversation).where(Conversation.id == conversation_id)
        conv_res = await self.db.execute(conv_stmt)
        conv = conv_res.scalar_one_or_none()

        if not conv:
            raise NotFoundError("Conversation not found.")

        # Authorization check: participant, SUPER_ADMIN, or assigned SECURITY_OFFICER
        is_participant = user.id in [conv.participant_1_id, conv.participant_2_id]
        is_authorized_staff = user.role == UserRole.SUPER_ADMIN
        if not is_participant and user.role == UserRole.SECURITY_OFFICER:
            claim_res = await self.db.execute(select(Claim).where(Claim.id == conv.claim_id))
            claim_obj = claim_res.scalar_one_or_none()
            is_authorized_staff = bool(
                claim_obj and (claim_obj.assigned_officer_id in (None, user.id))
            )
        if not (is_participant or is_authorized_staff):
            raise ForbiddenError("Unauthorized to view this conversation.")

        query = (
            select(Message)
            .options(selectinload(Message.attachments))
            .where(Message.conversation_id == conversation_id)
            .where(Message.is_deleted == False)  # noqa: E712
        )

        count_query = select(func.count()).select_from(query.subquery())
        total_res = await self.db.execute(count_query)
        total = total_res.scalar_one()

        query = query.order_by(Message.created_at.asc()).offset((page - 1) * page_size).limit(page_size)
        items_res = await self.db.execute(query)
        items = list(items_res.scalars().all())

        # Only participants mark incoming counterparty messages as read (not observing staff)
        if is_participant:
            now = datetime.now(timezone.utc)
            for msg in items:
                if msg.sender_id != user.id and not msg.is_read:
                    msg.is_read = True
                    msg.read_at = now
            await self.db.commit()

        return items, total

    async def send_message(
        self,
        conversation_id: uuid.UUID,
        sender: User,
        payload: MessageCreate,
    ) -> Message:
        """Send a message within an active conversation."""
        conv_stmt = select(Conversation).where(Conversation.id == conversation_id)
        conv_res = await self.db.execute(conv_stmt)
        conv = conv_res.scalar_one_or_none()

        if not conv:
            raise NotFoundError("Conversation not found.")

        if conv.status != ConversationStatus.ACTIVE:
            raise ForbiddenError("This conversation is currently blocked or closed.")

        clean_content = payload.content.strip()
        if not clean_content:
            raise ValidationError("Message content cannot be blank.")

        is_participant = sender.id in [conv.participant_1_id, conv.participant_2_id]
        is_authorized_staff = sender.role == UserRole.SUPER_ADMIN
        if not is_participant and sender.role == UserRole.SECURITY_OFFICER:
            claim_res = await self.db.execute(select(Claim).where(Claim.id == conv.claim_id))
            claim_obj = claim_res.scalar_one_or_none()
            is_authorized_staff = bool(
                claim_obj and (claim_obj.assigned_officer_id in (None, sender.id))
            )
        if not (is_participant or is_authorized_staff):
            raise ForbiddenError("Unauthorized to send messages in this conversation.")

        new_message = Message(
            conversation_id=conversation_id,
            sender_id=sender.id,
            content=clean_content,
            message_type=payload.message_type,
            is_read=False,
        )
        self.db.add(new_message)
        conv.last_message_at = datetime.now(timezone.utc)

        await self.db.commit()
        await self.db.refresh(new_message)

        # Load attachments list
        stmt = (
            select(Message)
            .options(selectinload(Message.attachments))
            .where(Message.id == new_message.id)
        )
        final_res = await self.db.execute(stmt)
        return final_res.scalar_one()
