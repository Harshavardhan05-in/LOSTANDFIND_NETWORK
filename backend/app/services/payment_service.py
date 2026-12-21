"""
FindNest Payment & Settlement Service.

Handles monetary reward payments using Razorpay escrow workflows:
initiating orders, verifying payment signatures, holding funds during investigation/verification,
and releasing settlements upon confirmed item handover.
"""

from __future__ import annotations

import hashlib
import hmac
import uuid
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.claim import Claim, ClaimStatus
from app.models.payment import PaymentRecord, PaymentStatus
from app.models.report import Report
from app.models.user import User, UserRole
from app.schemas.payment import CreateOrderRequest, VerifyPaymentRequest
from app.services.wallet_service import WalletService


class PaymentService:
    """Service handling monetary reward orders and escrow releases."""

    @staticmethod
    async def create_reward_order(
        db: AsyncSession,
        payer: User,
        payload: CreateOrderRequest,
    ) -> PaymentRecord:
        """Create a payment gateway order for item reward."""
        # 1. Fetch & lock claim to serialize concurrent order creation for the same claim
        claim_res = await db.execute(
            select(Claim)
            .where(Claim.id == payload.claim_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        claim = claim_res.scalar_one_or_none()
        if not claim:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Claim not found",
            )

        # 2. Verify lost report owner (payer)
        lost_res = await db.execute(
            select(Report).where(Report.id == claim.lost_report_id)
        )
        lost = lost_res.scalar_one_or_none()

        found_res = await db.execute(
            select(Report).where(Report.id == claim.found_report_id)
        )
        found = found_res.scalar_one_or_none()

        if not found:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Associated found report not found",
            )

        payee_id = found.user_id

        # Authorized if payer is claim owner or lost report owner
        is_owner = payer.id in (claim.claimant_id, lost.user_id if lost else None)
        if not is_owner and payer.role != UserRole.SUPER_ADMIN:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the item owner can fund a monetary reward",
            )

        # Verify claim is in a fundable status
        if claim.status in (ClaimStatus.REJECTED, ClaimStatus.CANCELLED, ClaimStatus.RESOLVED):
            claim_status_str = claim.status.value if hasattr(claim.status, "value") else str(claim.status)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot fund a reward for a claim in {claim_status_str} status",
            )

        # Check existing active, authorized, or settled payment for this claim
        existing_res = await db.execute(
            select(PaymentRecord).where(
                PaymentRecord.claim_id == claim.id,
                PaymentRecord.status.in_(
                    [
                        PaymentStatus.CREATED,
                        PaymentStatus.AUTHORIZED,
                        PaymentStatus.CAPTURED,
                        PaymentStatus.SETTLED,
                    ]
                ),
            )
        )
        existing_payment = existing_res.scalars().first()
        if existing_payment:
            existing_status = (
                existing_payment.status.value
                if hasattr(existing_payment.status, "value")
                else str(existing_payment.status)
            )
            if existing_status == PaymentStatus.SETTLED.value:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Reward for this claim has already been settled",
                )
            if existing_status in (PaymentStatus.AUTHORIZED.value, PaymentStatus.CAPTURED.value):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"A reward payment for this claim is already {existing_status} in escrow",
                )
            if existing_status == PaymentStatus.CREATED.value and existing_payment.amount != payload.amount:
                existing_payment.amount = payload.amount
                await db.commit()
                await db.refresh(existing_payment)
            return existing_payment

        # Generate unique order id
        mock_gateway_order_id = f"order_{uuid.uuid4().hex[:14]}"
        idempotency_key = f"reward_{claim.id}_{uuid.uuid4().hex[:8]}"

        payment = PaymentRecord(
            claim_id=claim.id,
            payer_id=payer.id,
            payee_id=payee_id,
            amount=payload.amount,
            currency=payload.currency,
            status=PaymentStatus.CREATED,
            payment_gateway="razorpay",
            gateway_order_id=mock_gateway_order_id,
            idempotency_key=idempotency_key,
            metadata_json={"claim_id": str(claim.id), "currency": payload.currency},
        )
        db.add(payment)
        await db.commit()
        await db.refresh(payment)
        return payment

    @staticmethod
    async def verify_payment(
        db: AsyncSession,
        payer: User,
        payload: VerifyPaymentRequest,
    ) -> PaymentRecord:
        """Verify Razorpay payment signature and mark payment authorized (held in escrow)."""
        # Lock Claim -> PaymentRecord in consistent hierarchy to prevent duplicate authorization
        order_claim_res = await db.execute(
            select(PaymentRecord.claim_id).where(
                PaymentRecord.gateway_order_id == payload.razorpay_order_id
            )
        )
        claim_id_row = order_claim_res.scalar_one_or_none()
        if not claim_id_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment order not found",
            )

        await db.execute(
            select(Claim)
            .where(Claim.id == claim_id_row)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        res = await db.execute(
            select(PaymentRecord)
            .where(PaymentRecord.gateway_order_id == payload.razorpay_order_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        payment = res.scalar_one_or_none()
        if not payment:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Payment order not found",
            )

        if payer.id != payment.payer_id and payer.role not in (
            UserRole.SECURITY_OFFICER,
            UserRole.SUPER_ADMIN,
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Unauthorized to verify this payment",
            )

        if payment.status != PaymentStatus.CREATED:
            pay_status_str = payment.status.value if hasattr(payment.status, "value") else str(payment.status)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Payment order is already in {pay_status_str} status",
            )

        sibling_active_res = await db.execute(
            select(PaymentRecord.id).where(
                PaymentRecord.claim_id == payment.claim_id,
                PaymentRecord.id != payment.id,
                PaymentRecord.status.in_(
                    [PaymentStatus.AUTHORIZED, PaymentStatus.CAPTURED, PaymentStatus.SETTLED]
                ),
            )
        )
        if sibling_active_res.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Another reward payment for this claim is already authorized or settled",
            )

        dup_pay_res = await db.execute(
            select(PaymentRecord).where(
                PaymentRecord.gateway_payment_id == payload.razorpay_payment_id,
                PaymentRecord.id != payment.id,
            )
        )
        if dup_pay_res.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Payment transaction ID has already been recorded",
            )

        # Signature verification
        if settings.RAZORPAY_KEY_SECRET:
            body = f"{payload.razorpay_order_id}|{payload.razorpay_payment_id}"
            expected_signature = hmac.new(
                settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
                body.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            if not hmac.compare_digest(expected_signature, payload.razorpay_signature):
                payment.status = PaymentStatus.FAILED
                payment.failure_reason = "Invalid signature verification"
                await db.commit()
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid payment signature",
                )
        elif settings.APP_ENV.lower() == "production":
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Payment verification secret is not configured for production.",
            )

        upd = await db.execute(
            update(PaymentRecord)
            .where(
                PaymentRecord.id == payment.id,
                PaymentRecord.status == PaymentStatus.CREATED,
            )
            .values(
                gateway_payment_id=payload.razorpay_payment_id,
                gateway_signature=payload.razorpay_signature,
                status=PaymentStatus.AUTHORIZED,
            )
        )
        if upd.rowcount != 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Payment order was already processed concurrently",
            )
        await db.commit()
        await db.refresh(payment)
        return payment

    @staticmethod
    async def release_settlement(
        db: AsyncSession,
        claim_id: uuid.UUID,
        commit: bool = True,
    ) -> PaymentRecord | None:
        """Release authorized reward funds to finder's wallet atomically upon completed handover."""
        res = await db.execute(
            select(PaymentRecord)
            .where(
                PaymentRecord.claim_id == claim_id,
                PaymentRecord.status.in_([PaymentStatus.AUTHORIZED, PaymentStatus.CAPTURED]),
            )
            .order_by(PaymentRecord.id.asc())
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        payment = res.scalars().first()
        if not payment:
            return None

        # Conditional state transition prevents double settlement under concurrency
        upd = await db.execute(
            update(PaymentRecord)
            .where(
                PaymentRecord.id == payment.id,
                PaymentRecord.status.in_([PaymentStatus.AUTHORIZED, PaymentStatus.CAPTURED]),
            )
            .values(status=PaymentStatus.SETTLED)
        )
        if upd.rowcount != 1:
            return None
        payment.status = PaymentStatus.SETTLED

        # Credit finder's wallet and increase reputation
        await WalletService.award_reputation_and_credits(
            db=db,
            user_id=payment.payee_id,
            points=50,
            credit_amount=payment.amount,
            reason=f"Reward payout settled for claim {claim_id}",
            reference_type="payment_reward",
            reference_id=payment.id,
            commit=False,
        )

        if commit:
            await db.commit()
            await db.refresh(payment)
        else:
            await db.flush()
        return payment

    @staticmethod
    async def get_payment_by_claim(
        db: AsyncSession,
        claim_id: uuid.UUID,
        user: User,
    ) -> PaymentRecord | None:
        """Get latest payment details for a claim."""
        res = await db.execute(
            select(PaymentRecord)
            .where(PaymentRecord.claim_id == claim_id)
            .order_by(PaymentRecord.created_at.desc())
        )
        records = list(res.scalars().all())
        if not records:
            return None
        active_statuses = {
            PaymentStatus.SETTLED.value,
            PaymentStatus.AUTHORIZED.value,
            PaymentStatus.CAPTURED.value,
            PaymentStatus.CREATED.value,
        }
        payment = next(
            (r for r in records if (r.status.value if hasattr(r.status, "value") else str(r.status)) in active_statuses),
            records[0],
        )
        if not payment:
            return None

        is_party = user.id in (payment.payer_id, payment.payee_id)
        is_staff = user.role in (UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN)
        if not (is_party or is_staff):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Unauthorized to view this payment",
            )
        return payment

    @staticmethod
    async def list_user_payments(
        db: AsyncSession,
        user: User,
    ) -> list[PaymentRecord]:
        """List all payments where user is payer or payee."""
        if user.role in (UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN):
            res = await db.execute(
                select(PaymentRecord).order_by(PaymentRecord.created_at.desc())
            )
            return list(res.scalars().all())

        res = await db.execute(
            select(PaymentRecord)
            .where((PaymentRecord.payer_id == user.id) | (PaymentRecord.payee_id == user.id))
            .order_by(PaymentRecord.created_at.desc())
        )
        return list(res.scalars().all())
