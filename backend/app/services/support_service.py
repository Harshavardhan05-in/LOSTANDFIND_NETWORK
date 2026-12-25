"""
FindNest Public & User Support Service.

Handles ticket creation, tracking by ticket number, responses, and resolution workflows.
"""

from __future__ import annotations

import uuid
from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.support import (
    SupportTicket,
    TicketCategory,
    TicketPriority,
    TicketResponse,
    TicketStatus,
)
from app.models.user import User, UserRole
from app.schemas.support import (
    SupportTicketResponse,
    TicketCreate,
    TicketResponseCreate,
    TicketResponseSchema,
    TicketUpdate,
)


class SupportService:
    """Service handling support inquiries and tickets."""

    @staticmethod
    def _serialize_for_caller(
        ticket: SupportTicket,
        user: User | None,
    ) -> SupportTicketResponse:
        """Serialize support ticket while stripping internal staff notes for non-staff callers."""
        is_staff = bool(user and user.role in (UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN))
        serialized = SupportTicketResponse.model_validate(ticket)
        if is_staff:
            return serialized
        visible_responses = [
            TicketResponseSchema.model_validate(r)
            for r in (ticket.responses or [])
            if not r.is_internal
        ]
        return serialized.model_copy(update={"responses": visible_responses})

    @staticmethod
    async def create_ticket(
        db: AsyncSession,
        payload: TicketCreate,
        user: User | None = None,
    ) -> SupportTicket:
        """Create a new support ticket (public or authenticated)."""
        ticket_number = f"FN-TICK-{uuid.uuid4().hex[:8].upper()}"

        ticket = SupportTicket(
            user_id=user.id if user else None,
            ticket_number=ticket_number,
            name=payload.name,
            email=payload.email,
            phone=payload.phone,
            subject=payload.subject,
            category=payload.category,
            description=payload.description,
            status=TicketStatus.OPEN,
            priority=payload.priority,
        )
        db.add(ticket)
        await db.commit()
        await db.refresh(ticket)
        return ticket

    @staticmethod
    async def get_ticket(
        db: AsyncSession,
        ticket_ref: str,
        user: User | None = None,
    ) -> SupportTicketResponse:
        """Get support ticket by UUID or ticket number with strict access and privacy checks."""
        query = select(SupportTicket)
        is_uuid_lookup = False
        try:
            val_uuid = uuid.UUID(ticket_ref)
            is_uuid_lookup = True
            query = query.where(or_(SupportTicket.id == val_uuid, SupportTicket.ticket_number == ticket_ref))
        except ValueError:
            query = query.where(SupportTicket.ticket_number == ticket_ref)

        res = await db.execute(query)
        ticket = res.scalar_one_or_none()
        if not ticket:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Support ticket not found",
            )

        is_staff = bool(user and user.role in (UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN))
        if not is_staff:
            if ticket.user_id is not None:
                if not user:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="Authentication required to access this ticket",
                    )
                if ticket.user_id != user.id and ticket.email.lower() != user.email.lower():
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="Unauthorized to access this ticket",
                    )
            elif user is None and is_uuid_lookup:
                # Anonymous lookup requires exact ticket_number token rather than UUID enumeration
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Ticket number required for anonymous tracking",
                )

        return SupportService._serialize_for_caller(ticket, user)

    @staticmethod
    async def add_response(
        db: AsyncSession,
        ticket_id: uuid.UUID,
        responder: User,
        payload: TicketResponseCreate,
    ) -> TicketResponse:
        """Add a reply or internal note to a support ticket thread."""
        res = await db.execute(
            select(SupportTicket).where(SupportTicket.id == ticket_id)
        )
        ticket = res.scalar_one_or_none()
        if not ticket:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Support ticket not found",
            )

        is_staff = responder.role in (UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN)
        is_owner = ticket.user_id == responder.id or ticket.email.lower() == responder.email.lower()

        if not (is_staff or is_owner):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Unauthorized to reply to this ticket",
            )

        resp = TicketResponse(
            ticket_id=ticket.id,
            responder_id=responder.id,
            message=payload.message,
            is_internal=payload.is_internal if is_staff else False,
        )
        db.add(resp)

        if is_staff and ticket.status == TicketStatus.OPEN:
            ticket.status = TicketStatus.IN_PROGRESS

        await db.commit()
        await db.refresh(resp)
        return resp

    @staticmethod
    async def update_ticket(
        db: AsyncSession,
        ticket_id: uuid.UUID,
        payload: TicketUpdate,
        staff_user: User,
    ) -> SupportTicket:
        """Update ticket status, priority, or assignee (staff only)."""
        res = await db.execute(
            select(SupportTicket).where(SupportTicket.id == ticket_id)
        )
        ticket = res.scalar_one_or_none()
        if not ticket:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Support ticket not found",
            )

        if payload.status:
            ticket.status = payload.status
        if payload.priority:
            ticket.priority = payload.priority
        if payload.assigned_to:
            staff_res = await db.execute(
                select(User).where(
                    User.id == payload.assigned_to,
                    User.role.in_([UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN]),
                )
            )
            if not staff_res.scalar_one_or_none():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="Assigned user must be an active Security Officer or Super Admin",
                )
            ticket.assigned_to = payload.assigned_to

        await db.commit()
        await db.refresh(ticket)
        return ticket

    @staticmethod
    async def list_tickets(
        db: AsyncSession,
        user: User,
        status: str | None = None,
    ) -> list[SupportTicketResponse]:
        """List tickets accessible to user without exposing internal staff notes."""
        stmt = select(SupportTicket).order_by(SupportTicket.created_at.desc())
        if user.role not in (UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN):
            stmt = stmt.where(SupportTicket.user_id == user.id)
        if status:
            try:
                parsed_status = TicketStatus(status.lower())
            except ValueError:
                raise HTTPException(
                    status_code=422,
                    detail=f"Invalid ticket status '{status}'",
                )
            stmt = stmt.where(SupportTicket.status == parsed_status)

        res = await db.execute(stmt)
        tickets = list(res.scalars().all())
        return [SupportService._serialize_for_caller(t, user) for t in tickets]
