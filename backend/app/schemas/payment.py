"""
FindNest Payment Schemas.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class CreateOrderRequest(BaseModel):
    """Schema to initiate a monetary reward payment order."""

    claim_id: uuid.UUID
    amount: Decimal = Field(..., gt=0, description="Reward amount in INR")
    currency: str = "INR"


class VerifyPaymentRequest(BaseModel):
    """Schema to verify and authorize a completed payment gateway transaction."""

    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


class PaymentOrderResponse(BaseModel):
    """Schema returned when a payment order is initiated."""

    order_id: str
    amount: Decimal
    currency: str
    status: str
    payment_record_id: uuid.UUID


class PaymentRecordResponse(BaseModel):
    """Schema for payment record details."""

    id: uuid.UUID
    claim_id: uuid.UUID
    payer_id: uuid.UUID
    payee_id: uuid.UUID
    amount: Decimal
    currency: str
    status: str
    payment_gateway: str
    gateway_order_id: str | None = None
    gateway_payment_id: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
