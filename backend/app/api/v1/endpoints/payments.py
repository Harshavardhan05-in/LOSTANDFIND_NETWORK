"""
FindNest Monetary Reward & Payment Endpoints.

Handles Razorpay payment orders, signature verification, and reward escrow queries.
"""

from __future__ import annotations

import uuid
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.payment import (
    CreateOrderRequest,
    PaymentOrderResponse,
    PaymentRecordResponse,
    VerifyPaymentRequest,
)
from app.services.payment_service import PaymentService

router = APIRouter()


@router.get("", response_model=list[PaymentRecordResponse])
async def list_payments(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List payment transactions involving current user."""
    return await PaymentService.list_user_payments(db, current_user)


@router.get("/claim/{claim_id}", response_model=PaymentRecordResponse | None)
async def get_claim_payment(
    claim_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get payment transaction for a specific claim."""
    return await PaymentService.get_payment_by_claim(db, claim_id, current_user)


@router.post("/orders", response_model=PaymentOrderResponse, status_code=status.HTTP_201_CREATED)
async def create_payment_order(
    payload: CreateOrderRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create gateway order for monetary reward escrow."""
    payment = await PaymentService.create_reward_order(db, current_user, payload)
    return {
        "order_id": payment.gateway_order_id or f"order_{payment.id.hex[:12]}",
        "amount": payment.amount,
        "currency": payment.currency,
        "status": payment.status.value if hasattr(payment.status, "value") else str(payment.status),
        "payment_record_id": payment.id,
    }


@router.post("/verify", response_model=PaymentRecordResponse)
async def verify_payment(
    payload: VerifyPaymentRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Verify cryptographic gateway signature upon payment completion and hold in escrow."""
    return await PaymentService.verify_payment(db, current_user, payload)
