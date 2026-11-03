"""
FindNest Payments, Rewards & Wallet Integration Tests.

Tests payment order initiation, cryptographic signature verification,
escrow hold, settlement upon recovery, and wallet ledger updates.
"""

from datetime import date
from decimal import Decimal
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.models.category import Category
from app.models.claim import Claim, ClaimStatus
from app.models.handover import HandoverMethod
from app.models.payment import PaymentStatus
from app.models.report import Report, ReportStatus, ReportType
from app.models.user import AccountStatus, User, UserRole


@pytest.mark.asyncio
async def test_initial_wallet_summary(client: AsyncClient, db_session: AsyncSession):
    """Test new user wallet summary initialization."""
    user = User(
        email="wallet_user@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Wallet",
        last_name="Tester",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    db_session.add(user)
    await db_session.commit()

    token = create_access_token(user.id)
    headers = {"Authorization": f"Bearer {token}"}

    res = await client.get("/api/v1/wallet/summary", headers=headers)
    assert res.status_code == 200, res.text
    data = res.json()
    assert float(data["account"]["balance"]) == 0.0
    assert data["account"]["is_frozen"] is False
    assert len(data["recent_transactions"]) == 0


@pytest.mark.asyncio
async def test_payment_escrow_and_settlement_on_handover(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """Test full payment lifecycle: create order -> verify escrow -> handover -> settlement credit."""
    # 1. Setup owner & finder
    owner = User(
        email="owner_pay@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Owner",
        last_name="Pay",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    finder = User(
        email="finder_pay@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Finder",
        last_name="Pay",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    category = Category(
        name="Electronics Pay",
        slug="electronics-pay",
    )
    db_session.add_all([owner, finder, category])
    await db_session.commit()

    owner_token = create_access_token(owner.id)
    finder_token = create_access_token(finder.id)
    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    finder_headers = {"Authorization": f"Bearer {finder_token}"}

    # 2. Setup Reports
    lost_report = Report(
        user_id=owner.id,
        category_id=category.id,
        type=ReportType.LOST,
        item_name="Sony WH-1000XM5 Headphones",
        description="Lost at Gachibowli stadium",
        reward_amount=Decimal("1500.00"),
        event_date=date(2026, 11, 2),
        state="Telangana",
        district="Rangareddy",
        city="Hyderabad",
        status=ReportStatus.ACTIVE,
    )
    found_report = Report(
        user_id=finder.id,
        category_id=category.id,
        type=ReportType.FOUND,
        item_name="Sony Headphones",
        description="Found at stadium entrance",
        event_date=date(2026, 11, 2),
        state="Telangana",
        district="Rangareddy",
        city="Hyderabad",
        status=ReportStatus.ACTIVE,
    )
    db_session.add_all([lost_report, found_report])
    await db_session.commit()

    # 3. Setup Claim
    claim = Claim(
        found_report_id=found_report.id,
        lost_report_id=lost_report.id,
        claimant_id=owner.id,
        status=ClaimStatus.APPROVED,
    )
    db_session.add(claim)
    await db_session.commit()

    # 4. Owner creates payment order for reward
    order_res = await client.post(
        "/api/v1/payments/orders",
        json={"claim_id": str(claim.id), "amount": 1500.00},
        headers=owner_headers,
    )
    assert order_res.status_code == 201, order_res.text
    order_data = order_res.json()
    order_id = order_data["order_id"]
    assert float(order_data["amount"]) == 1500.00
    assert order_data["status"] == PaymentStatus.CREATED.value

    # 5. Owner verifies payment (simulated Razorpay signature)
    verify_res = await client.post(
        "/api/v1/payments/verify",
        json={
            "razorpay_order_id": order_id,
            "razorpay_payment_id": "pay_mock_123456",
            "razorpay_signature": "mock_sig_valid",
        },
        headers=owner_headers,
    )
    assert verify_res.status_code == 200, verify_res.text
    verified_data = verify_res.json()
    assert verified_data["status"] == PaymentStatus.AUTHORIZED.value

    # 6. Schedule Handover
    sched_res = await client.post(
        "/api/v1/handover/schedule",
        json={"claim_id": str(claim.id), "method": HandoverMethod.DIRECT_USER.value},
        headers=owner_headers,
    )
    assert sched_res.status_code == 201
    handover_id = sched_res.json()["id"]

    # 7. Dual confirmation (Finder then Owner)
    await client.post(
        f"/api/v1/handover/{handover_id}/confirm",
        json={"notes": "Item delivered."},
        headers=finder_headers,
    )
    complete_res = await client.post(
        f"/api/v1/handover/{handover_id}/confirm",
        json={"notes": "Item received."},
        headers=owner_headers,
    )
    assert complete_res.status_code == 200
    assert complete_res.json()["status"] == "completed"

    # 8. Check Payment status is now SETTLED
    pay_check = await client.get(
        f"/api/v1/payments/claim/{claim.id}", headers=owner_headers
    )
    assert pay_check.status_code == 200
    assert pay_check.json()["status"] == PaymentStatus.SETTLED.value

    # 9. Check Finder's wallet has been credited ₹1,500 and points
    finder_wallet_res = await client.get(
        "/api/v1/wallet/summary", headers=finder_headers
    )
    assert finder_wallet_res.status_code == 200
    f_wallet = finder_wallet_res.json()
    assert float(f_wallet["account"]["balance"]) == 1500.00
    assert f_wallet["total_reputation_points"] >= 50
    assert len(f_wallet["recent_transactions"]) >= 1

    # Check transactions list
    tx_res = await client.get("/api/v1/wallet/transactions", headers=finder_headers)
    assert tx_res.status_code == 200
    assert len(tx_res.json()) >= 1
    assert float(tx_res.json()[0]["amount"]) == 1500.00
