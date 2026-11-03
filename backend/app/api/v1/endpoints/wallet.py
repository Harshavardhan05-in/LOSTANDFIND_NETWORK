"""
FindNest Platform Credits & Wallet Endpoints.

Retrieves virtual credit balance, transaction history, reputation score, and activity.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.wallet import CreditTransaction, ReputationHistory
from app.schemas.wallet import (
    CreditAccountResponse,
    CreditTransactionResponse,
    ReputationHistoryResponse,
    WalletSummaryResponse,
)
from app.services.wallet_service import WalletService

router = APIRouter()


@router.get("/summary", response_model=WalletSummaryResponse)
async def get_wallet_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve credits balance, earned credits, trust score, and recent transactions."""
    return await WalletService.get_wallet_summary(db, current_user)


@router.get("/transactions", response_model=list[CreditTransactionResponse])
async def list_wallet_transactions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List full transaction ledger for current user's wallet."""
    account = await WalletService.get_or_create_account(db, current_user.id)
    res = await db.execute(
        select(CreditTransaction)
        .where(CreditTransaction.account_id == account.id)
        .order_by(CreditTransaction.created_at.desc())
    )
    return list(res.scalars().all())


@router.get("/reputation", response_model=list[ReputationHistoryResponse])
async def get_reputation_history(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List reputation score milestone history for current user."""
    res = await db.execute(
        select(ReputationHistory)
        .where(ReputationHistory.user_id == current_user.id)
        .order_by(ReputationHistory.created_at.desc())
    )
    return list(res.scalars().all())
