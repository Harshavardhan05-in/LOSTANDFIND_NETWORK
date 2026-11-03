"""
FindNest Wallet and Reputation Schemas.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict


class CreditAccountResponse(BaseModel):
    """Schema for virtual credit account details."""

    id: uuid.UUID
    user_id: uuid.UUID
    balance: Decimal
    total_earned: Decimal
    total_spent: Decimal
    is_frozen: bool

    model_config = ConfigDict(from_attributes=True)


class CreditTransactionResponse(BaseModel):
    """Schema for a credit account transaction."""

    id: uuid.UUID
    account_id: uuid.UUID
    type: str
    amount: Decimal
    balance_after: Decimal
    description: str
    reference_type: str | None = None
    reference_id: uuid.UUID | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ReputationHistoryResponse(BaseModel):
    """Schema for reputation score history."""

    id: uuid.UUID
    user_id: uuid.UUID
    points: int
    reason: str
    total_after: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class WalletSummaryResponse(BaseModel):
    """Aggregated wallet summary including balance, trust score, and recent activity."""

    account: CreditAccountResponse
    trust_score: Decimal
    total_reputation_points: int
    recent_transactions: list[CreditTransactionResponse]
