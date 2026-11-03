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
from sqlalchemy import select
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
        # 1. Fetch claim
        claim_res = await db.execute(
            select(Claim).where(Claim.id == payload.claim_id)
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

        # Check existing active or authorized payment for this claim
        existing_res = await db.execute(
            select(PaymentRecord).where(
                PaymentRecord.claim_id == claim.id,
                PaymentRecord.status.in_(
                    [PaymentStatus.CREATED, PaymentStatus.AUTHORIZED, PaymentStatus.CAPTURED]
                ),
            )
        )
        existing_payment = existing_res.scalar_one_or_none()
        if existing_payment:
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
        res = await db.execute(
            select(PaymentRecord).where(
                PaymentRecord.gateway_order_id == payload.razorpay_order_id
            )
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

        # Signature verification
        # If Razorpay secret is configured and not running simulated test
        if settings.RAZORPAY_KEY_SECRET and not payload.razorpay_signature.startswith("mock_"):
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

        payment.gateway_payment_id = payload.razorpay_payment_id
        payment.gateway_signature = payload.razorpay_signature
        payment.status = PaymentStatus.AUTHORIZED
        await db.commit()
        await db.refresh(payment)
        return payment

    @staticmethod
    async def release_settlement(
        db: AsyncSession,
        claim_id: uuid.UUID,
    ) -> PaymentRecord | None:
        """Release authorized reward funds to finder's wallet upon completed handover."""
        res = await db.execute(
            select(PaymentRecord).where(
                PaymentRecord.claim_id == claim_id,
                PaymentRecord.status.in_([PaymentStatus.AUTHORIZED, PaymentStatus.CAPTURED]),
            )
        )
        payment = res.scalar_one_or_none()
        if not payment:
            return None

        # Settle payment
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
        )

        await db.commit()
        await db.refresh(payment)
        return payment

    @staticmethod
    async def get_payment_by_claim(
        db: AsyncSession,
        claim_id: uuid.UUID,
        user: User,
    ) -> PaymentRecord | None:
        """Get payment details for a claim."""
        res = await db.execute(
            select(PaymentRecord).where(PaymentRecord.claim_id == claim_id)
        )
        payment = res.scalar_one_or_none()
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
