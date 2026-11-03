"""
FindNest Handover and Recovery Endpoints.

Handles scheduling of safe handovers, dual-party confirmation, recovery record creation,
dispute submission, and safe meeting spot retrieval.
"""

from __future__ import annotations

import uuid
from typing import Any
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.handover import (
    DisputeResponse,
    HandoverConfirmRequest,
    HandoverDisputeCreate,
    HandoverResponse,
    HandoverScheduleCreate,
    RecoveryRecordResponse,
)
from app.services.handover_service import HandoverService

router = APIRouter()


@router.get("/safe-spots")
async def get_safe_spots(
    state: str | None = Query(None, description="Filter safe spots by State"),
    district: str | None = Query(None, description="Filter safe spots by District"),
) -> list[dict[str, Any]]:
    """Get verified safe handover meeting locations (Police stations, transit hubs, etc.)."""
    return HandoverService.get_safe_locations(state=state, district=district)


@router.get("", response_model=list[HandoverResponse])
@router.get("/", response_model=list[HandoverResponse])
async def list_user_handovers(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List handovers that the current user is participating in or overseeing."""
    return await HandoverService.list_handovers_for_user(db, current_user)


@router.post("/schedule", response_model=HandoverResponse, status_code=status.HTTP_201_CREATED)
async def schedule_handover(
    payload: HandoverScheduleCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Schedule a handover meeting (direct user or officer-coordinated)."""
    return await HandoverService.schedule_handover(db, current_user, payload)


@router.get("/{handover_id}", response_model=HandoverResponse)
async def get_handover_details(
    handover_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get handover record details."""
    return await HandoverService.get_handover_by_id(db, handover_id, current_user)


@router.post("/{handover_id}/confirm")
async def confirm_handover(
    handover_id: uuid.UUID,
    payload: HandoverConfirmRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Dual-party handover confirmation. Both owner and finder must confirm."""
    handover, recovery = await HandoverService.confirm_handover(
        db, handover_id, current_user, payload
    )
    return {
        "success": True,
        "message": (
            "Handover successfully completed and item marked recovered!"
            if handover.status == "completed"
            else "Confirmation registered. Awaiting counterparty confirmation."
        ),
        "status": handover.status.value,
        "owner_confirmed": handover.owner_confirmed,
        "finder_confirmed": handover.finder_confirmed,
        "recovery_id": str(recovery.id) if recovery else None,
    }


@router.post("/{handover_id}/dispute", response_model=DisputeResponse, status_code=status.HTTP_201_CREATED)
async def raise_handover_dispute(
    handover_id: uuid.UUID,
    payload: HandoverDisputeCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Raise a dispute if there is an issue during the handover meeting."""
    return await HandoverService.raise_dispute(db, handover_id, current_user, payload)
