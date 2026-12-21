"""
FindNest Wallet & Reputation Service.

Manages user credit balances, transaction logs, reputation history,
and trust score updates upon successful item recoveries.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, UserProfile
from app.models.wallet import (
    CreditAccount,
    CreditTransaction,
    ReputationHistory,
    TransactionType,
)


class WalletService:
    """Service handling virtual credit accounts and user trust scoring."""

    @staticmethod
    async def get_or_create_account(
        db: AsyncSession,
        user_id: uuid.UUID,
        commit: bool = True,
    ) -> CreditAccount:
        """Fetch existing credit account or create a new one concurrency-safely."""
        res = await db.execute(
            select(CreditAccount).where(CreditAccount.user_id == user_id)
        )
        account = res.scalar_one_or_none()
        if not account:
            try:
                async with db.begin_nested():
                    account = CreditAccount(
                        user_id=user_id,
                        balance=Decimal("0.00"),
                        total_earned=Decimal("0.00"),
                        total_spent=Decimal("0.00"),
                        is_frozen=False,
                    )
                    db.add(account)
                    await db.flush()
            except IntegrityError:
                res = await db.execute(
                    select(CreditAccount).where(CreditAccount.user_id == user_id)
                )
                account = res.scalar_one()
            if commit:
                await db.commit()
                await db.refresh(account)
        return account

    @staticmethod
    async def award_reputation_and_credits(
        db: AsyncSession,
        user_id: uuid.UUID,
        points: int,
        credit_amount: Decimal = Decimal("0.00"),
        reason: str = "Successful item recovery",
        reference_type: str | None = None,
        reference_id: uuid.UUID | None = None,
        commit: bool = True,
    ) -> CreditAccount:
        """Award reputation points and optional platform credits to a user idempotently."""
        account = await WalletService.get_or_create_account(db, user_id, commit=False)

        # Lock CreditAccount row deterministically before checking/applying credits & reputation
        locked_acc_res = await db.execute(
            select(CreditAccount)
            .where(CreditAccount.id == account.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        account = locked_acc_res.scalar_one()

        if reference_type and reference_id:
            dup_rep = await db.execute(
                select(ReputationHistory.id).where(
                    ReputationHistory.user_id == user_id,
                    ReputationHistory.reference_type == reference_type,
                    ReputationHistory.reference_id == reference_id,
                )
            )
            dup_tx = None
            if credit_amount > Decimal("0.00"):
                dup_tx = (
                    await db.execute(
                        select(CreditTransaction.id).where(
                            CreditTransaction.account_id == account.id,
                            CreditTransaction.reference_type == reference_type,
                            CreditTransaction.reference_id == reference_id,
                        )
                    )
                ).scalar_one_or_none()
            if dup_rep.scalar_one_or_none() or dup_tx:
                return account

        # 1. Update user profile trust score
        prof_res = await db.execute(
            select(UserProfile)
            .where(UserProfile.user_id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        profile = prof_res.scalar_one_or_none()
        if profile:
            profile.trust_score = min(
                Decimal("100.00"), profile.trust_score + Decimal(str(points))
            )

        # 2. Add reputation history
        rep_total_res = await db.execute(
            select(func.coalesce(func.sum(ReputationHistory.points), 0)).where(
                ReputationHistory.user_id == user_id
            )
        )
        current_total = rep_total_res.scalar_one() + points

        rep_entry = ReputationHistory(
            user_id=user_id,
            points=points,
            reason=reason,
            reference_type=reference_type,
            reference_id=reference_id,
            total_after=current_total,
        )
        db.add(rep_entry)

        # 3. If credit amount awarded, record transaction
        if credit_amount > Decimal("0.00"):
            account.balance += credit_amount
            account.total_earned += credit_amount

            tx = CreditTransaction(
                account_id=account.id,
                type=TransactionType.EARNED,
                amount=credit_amount,
                balance_after=account.balance,
                description=reason,
                reference_type=reference_type,
                reference_id=reference_id,
            )
            db.add(tx)

        if commit:
            await db.commit()
            await db.refresh(account)
        else:
            await db.flush()
        return account

    @staticmethod
    async def get_wallet_summary(
        db: AsyncSession, user: User
    ) -> dict:
        """Retrieve aggregated wallet details including balance and history."""
        account = await WalletService.get_or_create_account(db, user.id)

        # Get trust score
        prof_res = await db.execute(
            select(UserProfile).where(UserProfile.user_id == user.id)
        )
        profile = prof_res.scalar_one_or_none()
        trust_score = profile.trust_score if profile else Decimal("0.00")

        # Get total reputation points
        rep_total_res = await db.execute(
            select(func.coalesce(func.sum(ReputationHistory.points), 0)).where(
                ReputationHistory.user_id == user.id
            )
        )
        total_points = rep_total_res.scalar_one()

        # Get recent transactions
        tx_res = await db.execute(
            select(CreditTransaction)
            .where(CreditTransaction.account_id == account.id)
            .order_by(CreditTransaction.created_at.desc())
            .limit(20)
        )
        recent_txs = list(tx_res.scalars().all())

        return {
            "account": account,
            "trust_score": trust_score,
            "total_reputation_points": total_points,
            "recent_transactions": recent_txs,
        }
