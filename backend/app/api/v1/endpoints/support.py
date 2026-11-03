"""
FindNest Public Support & Complaints Endpoints.

Handles public or authenticated ticket submission, tracking, responses, and status resolution.
"""

from __future__ import annotations

import uuid
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user, get_optional_user, require_role
from app.models.user import User, UserRole
from app.schemas.support import (
    SupportTicketResponse,
    TicketCreate,
    TicketResponseCreate,
    TicketResponseSchema,
    TicketUpdate,
)
from app.services.support_service import SupportService

router = APIRouter()


@router.post("/tickets", response_model=SupportTicketResponse, status_code=status.HTTP_201_CREATED)
async def submit_support_ticket(
    payload: TicketCreate,
    current_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """Submit a public or authenticated support/complaint ticket."""
    return await SupportService.create_ticket(db, payload, current_user)


@router.get("/tickets", response_model=list[SupportTicketResponse])
async def list_support_tickets(
    status: str | None = Query(None, description="Filter by status"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List tickets for the current user or all tickets for staff."""
    return await SupportService.list_tickets(db, current_user, status=status)


@router.get("/tickets/{ticket_ref}", response_model=SupportTicketResponse)
async def get_support_ticket(
    ticket_ref: str,
    current_user: User | None = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    """Get ticket by ID or unique ticket number."""
    return await SupportService.get_ticket(db, ticket_ref, current_user)


@router.post("/tickets/{ticket_id}/responses", response_model=TicketResponseSchema, status_code=status.HTTP_201_CREATED)
async def reply_to_ticket(
    ticket_id: uuid.UUID,
    payload: TicketResponseCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Add a response or internal comment to a support ticket thread."""
    return await SupportService.add_response(db, ticket_id, current_user, payload)


@router.put("/tickets/{ticket_id}", response_model=SupportTicketResponse)
async def update_ticket_status(
    ticket_id: uuid.UUID,
    payload: TicketUpdate,
    current_user: User = Depends(require_role(UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Update ticket priority, status, or assignee (staff only)."""
    return await SupportService.update_ticket(db, ticket_id, payload, current_user)
