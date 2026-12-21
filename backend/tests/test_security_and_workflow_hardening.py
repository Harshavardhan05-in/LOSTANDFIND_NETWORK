"""
Regression tests for FindNest security, data-integrity, and workflow hardening.
"""

import asyncio
from datetime import date
from decimal import Decimal
import hashlib
import hmac
from pathlib import Path
from unittest.mock import patch
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.models import Base
from app.models.category import Category
from app.models.claim import Claim, ClaimStatus
from app.models.handover import HandoverMethod, HandoverRecord, HandoverStatus, RecoveryRecord
from app.models.match import AIMatch, MatchStatus
from app.models.message import Conversation, ConversationStatus, Message
from app.models.payment import PaymentRecord, PaymentStatus
from app.models.report import PrivateItemDetail, Report, ReportStatus, ReportType
from app.models.support import TicketCategory, TicketPriority, TicketResponse, TicketStatus
from app.models.user import AccountStatus, SecurityOfficerProfile, User, UserProfile, UserRole
from app.models.wallet import CreditAccount, CreditTransaction, ReputationHistory
from app.schemas.handover import HandoverConfirmRequest
from app.schemas.payment import CreateOrderRequest, VerifyPaymentRequest
from app.services.handover_service import HandoverService
from app.services.payment_service import PaymentService
from app.services.wallet_service import WalletService


@pytest.mark.asyncio
async def test_admin_officers_list_update_self_guard_and_enum_validation(
    client: AsyncClient, db_session: AsyncSession
):
    """Verify GET /admin/officers works, guards non-officers/self-lockout, and rejects invalid enums cleanly."""
    admin = User(
        email="sec_admin@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Main",
        last_name="Admin",
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    citizen = User(
        email="sec_citizen@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Regular",
        last_name="Citizen",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    officer = User(
        email="sec_officer@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Field",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    db_session.add_all([admin, citizen, officer])
    await db_session.flush()
    db_session.add(
        SecurityOfficerProfile(
            user_id=officer.id,
            badge_number="TS-TEST-001",
            is_available=True,
            is_verified=True,
        )
    )
    await db_session.commit()

    admin_headers = {"Authorization": f"Bearer {create_access_token(str(admin.id))}"}

    # 1. Previously crashed with AttributeError on RecoveryRecord.verified_by_officer_id
    list_res = await client.get("/api/v1/admin/officers", headers=admin_headers)
    assert list_res.status_code == 200, list_res.text
    assert any(o["badge_number"] == "TS-TEST-001" for o in list_res.json())

    # 2. Cannot target a non-officer in PUT /admin/officers/{user_id}
    non_off = await client.put(
        f"/api/v1/admin/officers/{citizen.id}",
        json={"is_available": False},
        headers=admin_headers,
    )
    assert non_off.status_code == 404

    # 3. Cannot overwrite SUPER_ADMIN via POST /admin/officers
    overwrite_res = await client.post(
        "/api/v1/admin/officers",
        json={
            "email": "sec_admin@findnest.in",
            "password": "Password123!",
            "first_name": "Evil",
            "last_name": "Overwrite",
            "station": "HQ",
        },
        headers=admin_headers,
    )
    assert overwrite_res.status_code == 400

    # 4. Super Admin cannot self-suspend or self-demote
    self_demote = await client.put(
        f"/api/v1/admin/users/{admin.id}",
        json={"role": UserRole.INDIVIDUAL.value, "reason": "Testing self-demotion guard"},
        headers=admin_headers,
    )
    assert self_demote.status_code == 400
    self_suspend = await client.put(
        f"/api/v1/admin/users/{admin.id}",
        json={"status": AccountStatus.SUSPENDED.value, "reason": "Testing self-suspension guard"},
        headers=admin_headers,
    )
    assert self_suspend.status_code == 400

    # 5. Invalid status filter returns 422 instead of 500
    bad_enum = await client.get("/api/v1/admin/reports?status=not_a_real_status", headers=admin_headers)
    assert bad_enum.status_code == 422


@pytest.mark.asyncio
async def test_support_ticket_idor_and_internal_notes_redaction(
    client: AsyncClient, db_session: AsyncSession
):
    """Verify support tickets block unauthorized access and strip internal staff notes for non-staff."""
    owner = User(
        email="sup_owner@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Ticket",
        last_name="Owner",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    stranger = User(
        email="sup_stranger@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Curious",
        last_name="User",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    staff = User(
        email="sup_staff@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Staff",
        last_name="Agent",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    db_session.add_all([owner, stranger, staff])
    await db_session.commit()

    owner_headers = {"Authorization": f"Bearer {create_access_token(str(owner.id))}"}
    stranger_headers = {"Authorization": f"Bearer {create_access_token(str(stranger.id))}"}
    staff_headers = {"Authorization": f"Bearer {create_access_token(str(staff.id))}"}

    # Anonymous ticket
    anon_res = await client.post(
        "/api/v1/support/tickets",
        json={
            "name": "Anon",
            "email": "anon@example.com",
            "subject": "Public inquiry about claim",
            "category": TicketCategory.GENERAL_INQUIRY.value,
            "description": "How long does item verification usually take?",
            "priority": TicketPriority.LOW.value,
        },
    )
    assert anon_res.status_code == 201
    anon_id = anon_res.json()["id"]
    anon_number = anon_res.json()["ticket_number"]

    # Authenticated ticket
    auth_res = await client.post(
        "/api/v1/support/tickets",
        json={
            "name": "Ticket Owner",
            "email": "sup_owner@findnest.in",
            "subject": "Private complaint",
            "category": TicketCategory.COMPLAINT.value,
            "description": "Sensitive user issue containing private account notes.",
            "priority": TicketPriority.HIGH.value,
        },
        headers=owner_headers,
    )
    assert auth_res.status_code == 201
    auth_id = auth_res.json()["id"]
    auth_number = auth_res.json()["ticket_number"]

    # Add one internal note and one public reply
    await client.post(
        f"/api/v1/support/tickets/{auth_id}/responses",
        json={"message": "INTERNAL ONLY: suspect alt account", "is_internal": True},
        headers=staff_headers,
    )
    await client.post(
        f"/api/v1/support/tickets/{auth_id}/responses",
        json={"message": "We are reviewing your request.", "is_internal": False},
        headers=staff_headers,
    )

    # Unauthenticated caller CANNOT read authenticated ticket or enumerate anonymous ticket by UUID
    assert (await client.get(f"/api/v1/support/tickets/{auth_number}")).status_code == 401
    assert (await client.get(f"/api/v1/support/tickets/{auth_id}")).status_code == 401
    assert (await client.get(f"/api/v1/support/tickets/{anon_id}")).status_code == 401
    # Tracking anonymous ticket by ticket_number succeeds
    assert (await client.get(f"/api/v1/support/tickets/{anon_number}")).status_code == 200

    # Stranger gets 403
    assert (await client.get(f"/api/v1/support/tickets/{auth_number}", headers=stranger_headers)).status_code == 403

    # Owner gets ticket with ONLY non-internal reply (internal note still preserved in DB for staff)
    owner_view = await client.get(f"/api/v1/support/tickets/{auth_number}", headers=owner_headers)
    assert owner_view.status_code == 200
    owner_msgs = [r["message"] for r in owner_view.json()["responses"]]
    assert owner_msgs == ["We are reviewing your request."]

    staff_view = await client.get(f"/api/v1/support/tickets/{auth_number}", headers=staff_headers)
    assert staff_view.status_code == 200
    assert len(staff_view.json()["responses"]) == 2

    # Confirm internal row was NOT deleted from DB
    db_count = len((await db_session.execute(select(TicketResponse).where(TicketResponse.ticket_id == uuid.UUID(auth_id)))).scalars().all())
    assert db_count == 2


@pytest.mark.asyncio
async def test_payment_signature_no_mock_bypass_in_prod_and_no_replay(
    client: AsyncClient, db_session: AsyncSession
):
    """Verify mock_ signature prefix cannot bypass HMAC verification when RAZORPAY_KEY_SECRET is set, and replay fails."""
    owner = User(
        email="pay_sec_owner@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Pay",
        last_name="Owner",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    finder = User(
        email="pay_sec_finder@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Pay",
        last_name="Finder",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat = Category(name="PaySecCat", slug="pay-sec-cat")
    db_session.add_all([owner, finder, cat])
    await db_session.flush()

    lost = Report(
        user_id=owner.id, category_id=cat.id, type=ReportType.LOST,
        item_name="Watch", description="Lost watch near gate", event_date=date.today(),
        state="Telangana", district="Hyderabad",
        status=ReportStatus.ACTIVE, reward_amount=Decimal("500.00"),
    )
    found = Report(
        user_id=finder.id, category_id=cat.id, type=ReportType.FOUND,
        item_name="Watch", description="Found watch near gate", event_date=date.today(),
        state="Telangana", district="Hyderabad",
        status=ReportStatus.ACTIVE,
    )
    db_session.add_all([lost, found])
    await db_session.flush()
    claim = Claim(
        lost_report_id=lost.id, found_report_id=found.id,
        claimant_id=owner.id, status=ClaimStatus.APPROVED,
    )
    db_session.add(claim)
    await db_session.commit()

    owner_headers = {"Authorization": f"Bearer {create_access_token(str(owner.id))}"}
    order_res = await client.post(
        "/api/v1/payments/orders",
        json={"claim_id": str(claim.id), "amount": 500.00},
        headers=owner_headers,
    )
    assert order_res.status_code == 201
    order_id = order_res.json()["order_id"]

    # Even with "mock_" prefix, configured RAZORPAY_KEY_SECRET enforces HMAC verification
    with patch.object(settings, "RAZORPAY_KEY_SECRET", "prod_secret_key_123"):
        forged = await client.post(
            "/api/v1/payments/verify",
            json={
                "razorpay_order_id": order_id,
                "razorpay_payment_id": "pay_forged_1",
                "razorpay_signature": "mock_bypass_attempt",
            },
            headers=owner_headers,
        )
        assert forged.status_code == 400

    # Create fresh order and verify with valid HMAC signature
    order_res2 = await client.post(
        "/api/v1/payments/orders",
        json={"claim_id": str(claim.id), "amount": 500.00},
        headers=owner_headers,
    )
    assert order_res2.status_code == 201
    order_id2 = order_res2.json()["order_id"]
    payment_id2 = "pay_valid_hmac_1"
    valid_sig = hmac.new(
        b"prod_secret_key_123",
        f"{order_id2}|{payment_id2}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    with patch.object(settings, "RAZORPAY_KEY_SECRET", "prod_secret_key_123"):
        ok_verify = await client.post(
            "/api/v1/payments/verify",
            json={
                "razorpay_order_id": order_id2,
                "razorpay_payment_id": payment_id2,
                "razorpay_signature": valid_sig,
            },
            headers=owner_headers,
        )
        assert ok_verify.status_code == 200
        assert ok_verify.json()["status"] == PaymentStatus.AUTHORIZED.value

        # Replay on already AUTHORIZED order is rejected
        replay = await client.post(
            "/api/v1/payments/verify",
            json={
                "razorpay_order_id": order_id2,
                "razorpay_payment_id": "pay_valid_hmac_2",
                "razorpay_signature": valid_sig,
            },
            headers=owner_headers,
        )
        assert replay.status_code == 400

    # get_payment_by_claim works cleanly even with multiple PaymentRecords (FAILED + AUTHORIZED)
    get_pay = await client.get(f"/api/v1/payments/claim/{claim.id}", headers=owner_headers)
    assert get_pay.status_code == 200
    assert get_pay.json()["gateway_order_id"] == order_id2


@pytest.mark.asyncio
async def test_handover_finder_listing_dispute_guards_and_match_idor_privacy(
    client: AsyncClient, db_session: AsyncSession
):
    """Verify Finder sees handovers, disputed handovers cannot complete, and match IDOR/private_details are blocked."""
    owner = User(
        email="h_sec_owner@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Owner",
        last_name="One",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    finder = User(
        email="h_sec_finder@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Finder",
        last_name="Two",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    stranger = User(
        email="h_sec_stranger@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Stranger",
        last_name="Three",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat = Category(name="HandoverSecCat", slug="handover-sec-cat")
    db_session.add_all([owner, finder, stranger, cat])
    await db_session.flush()

    lost = Report(
        user_id=owner.id, category_id=cat.id, type=ReportType.LOST,
        item_name="Bag", description="Black backpack", event_date=date.today(),
        state="Telangana", district="Hyderabad",
        status=ReportStatus.ACTIVE,
    )
    found = Report(
        user_id=finder.id, category_id=cat.id, type=ReportType.FOUND,
        item_name="Bag", description="Black backpack found", event_date=date.today(),
        state="Telangana", district="Hyderabad",
        status=ReportStatus.ACTIVE,
    )
    db_session.add_all([lost, found])
    await db_session.flush()
    db_session.add(PrivateItemDetail(report_id=lost.id, unique_marks="Secret monogram inside pocket"))
    match_row = AIMatch(
        lost_report_id=lost.id,
        found_report_id=found.id,
        overall_confidence=Decimal("0.8800"),
        status=MatchStatus.PENDING,
    )
    claim = Claim(
        lost_report_id=lost.id, found_report_id=found.id,
        claimant_id=owner.id, status=ClaimStatus.APPROVED,
    )
    db_session.add_all([match_row, claim])
    await db_session.commit()

    owner_headers = {"Authorization": f"Bearer {create_access_token(str(owner.id))}"}
    finder_headers = {"Authorization": f"Bearer {create_access_token(str(finder.id))}"}
    stranger_headers = {"Authorization": f"Bearer {create_access_token(str(stranger.id))}"}

    # 1. Stranger cannot pass ?report_id= to read another user's matches (IDOR fix)
    idor_matches = await client.get(
        f"/api/v1/matches/my?report_id={lost.id}",
        headers=stranger_headers,
    )
    assert idor_matches.status_code == 200
    assert idor_matches.json()["total"] == 0

    # 2. Finder CAN see the match, but lost_report.private_details MUST be redacted
    finder_matches = await client.get("/api/v1/matches/my", headers=finder_headers)
    assert finder_matches.status_code == 200
    assert finder_matches.json()["total"] == 1
    assert finder_matches.json()["items"][0]["lost_report"]["private_details"] is None

    # PrivateItemDetail remains intact in DB
    priv = (await db_session.execute(select(PrivateItemDetail).where(PrivateItemDetail.report_id == lost.id))).scalar_one_or_none()
    assert priv is not None

    # 3. Handover listing includes Finder
    sched_res = await client.post(
        "/api/v1/handover/schedule",
        json={"claim_id": str(claim.id), "method": HandoverMethod.DIRECT_USER.value},
        headers=owner_headers,
    )
    assert sched_res.status_code == 201
    h_id = sched_res.json()["id"]

    finder_handovers = await client.get("/api/v1/handover/", headers=finder_headers)
    assert finder_handovers.status_code == 200
    assert any(h["id"] == h_id for h in finder_handovers.json())

    # 4. Disputed handover cannot be confirmed
    disp_res = await client.post(
        f"/api/v1/handover/{h_id}/dispute",
        json={"description": "Party failed to arrive at Cyberabad Police desk."},
        headers=owner_headers,
    )
    assert disp_res.status_code == 201
    confirm_disputed = await client.post(
        f"/api/v1/handover/{h_id}/confirm",
        json={"notes": "Trying to bypass dispute"},
        headers=finder_headers,
    )
    assert confirm_disputed.status_code == 400


@pytest.mark.asyncio
async def test_auth_phone_conflict_users_delete_notifications_404_messages_and_claims_guards(
    client: AsyncClient, db_session: AsyncSession
):
    """Verify duplicate phone conflict, user self-deactivation, notification 404, blank message rejection, and claim guards."""
    # Register user 1 with phone
    r1 = await client.post(
        "/api/v1/auth/register",
        json={
            "first_name": "Phone",
            "last_name": "One",
            "email": "phone1@findnest.in",
            "phone": "+919000011111",
            "password": "Password123!",
        },
    )
    assert r1.status_code == 201

    # Duplicate phone returns 409 Conflict instead of unhandled 500
    r2 = await client.post(
        "/api/v1/auth/register",
        json={
            "first_name": "Phone",
            "last_name": "Two",
            "email": "phone2@findnest.in",
            "phone": "+919000011111",
            "password": "Password123!",
        },
    )
    assert r2.status_code == 409

    # Login updates last_login; invalid refresh token sub returns 401
    login_res = await client.post(
        "/api/v1/auth/login",
        json={"email": "phone1@findnest.in", "password": "Password123!"},
    )
    assert login_res.status_code == 200
    token1 = login_res.json()["access_token"]
    headers1 = {"Authorization": f"Bearer {token1}"}

    u1 = (await db_session.execute(select(User).where(User.email == "phone1@findnest.in"))).scalar_one()
    assert u1.last_login is not None

    # Notification missing ID returns 404 (not 200)
    missing_notif = await client.patch(
        f"/api/v1/notifications/{uuid.uuid4()}/read",
        headers=headers1,
    )
    assert missing_notif.status_code == 404

    # Deactivate account via DELETE /users/me blocks subsequent protected requests
    del_me = await client.delete("/api/v1/users/me", headers=headers1)
    assert del_me.status_code == 200
    after_del = await client.get("/api/v1/users/me", headers=headers1)
    assert after_del.status_code == 403


@pytest.mark.asyncio
async def test_claim_guards_blank_message_rejection_and_officer_assignment_validation(
    client: AsyncClient, db_session: AsyncSession
):
    """Verify claim status/match validation, blank message rejection, and officer assignment checks."""
    owner = User(
        email="cl_owner@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Claim",
        last_name="Owner",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    finder = User(
        email="cl_finder@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Claim",
        last_name="Finder",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    officer = User(
        email="cl_officer@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Claim",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat = Category(name="ClaimSecCat", slug="claim-sec-cat")
    db_session.add_all([owner, finder, officer, cat])
    await db_session.flush()
    db_session.add(SecurityOfficerProfile(user_id=officer.id, badge_number="TS-CL-99", is_available=True))

    lost_active = Report(
        user_id=owner.id, category_id=cat.id, type=ReportType.LOST,
        item_name="Silver Keyring", description="Lost near gate", event_date=date.today(),
        state="Telangana", district="Hyderabad",
        status=ReportStatus.ACTIVE,
    )
    lost_cancelled = Report(
        user_id=owner.id, category_id=cat.id, type=ReportType.LOST,
        item_name="Old Umbrella", description="Cancelled item", event_date=date.today(),
        state="Telangana", district="Hyderabad",
        status=ReportStatus.CANCELLED,
    )
    found_active = Report(
        user_id=finder.id, category_id=cat.id, type=ReportType.FOUND,
        item_name="Silver Keyring", description="Found near gate", event_date=date.today(),
        state="Telangana", district="Hyderabad",
        status=ReportStatus.ACTIVE,
    )
    db_session.add_all([lost_active, lost_cancelled, found_active])
    await db_session.commit()

    owner_headers = {"Authorization": f"Bearer {create_access_token(str(owner.id))}"}
    officer_headers = {"Authorization": f"Bearer {create_access_token(str(officer.id))}"}

    # 1. Cannot claim using a CANCELLED report
    bad_claim = await client.post(
        "/api/v1/claims/",
        json={
            "lost_report_id": str(lost_cancelled.id),
            "found_report_id": str(found_active.id),
            "evidence": [],
            "answers": [],
        },
        headers=owner_headers,
    )
    assert bad_claim.status_code == 422

    # 2. Valid claim succeeds; duplicate active claim for same pair is rejected
    ok_claim = await client.post(
        "/api/v1/claims/",
        json={
            "lost_report_id": str(lost_active.id),
            "found_report_id": str(found_active.id),
            "evidence": [],
            "answers": [],
        },
        headers=owner_headers,
    )
    assert ok_claim.status_code == 201
    claim_id = ok_claim.json()["id"]

    dup_claim = await client.post(
        "/api/v1/claims/",
        json={
            "lost_report_id": str(lost_active.id),
            "found_report_id": str(found_active.id),
            "evidence": [],
            "answers": [],
        },
        headers=owner_headers,
    )
    assert dup_claim.status_code == 422

    # 3. Officer case status filter rejects invalid enum cleanly with 422
    bad_filter = await client.get("/api/v1/officer/cases?status_filter=bogus", headers=officer_headers)
    assert bad_filter.status_code == 422

    # 4. Officer assign rejects non-officer target
    bad_assign = await client.post(
        "/api/v1/officer/assign",
        json={"officer_id": str(owner.id), "claim_id": claim_id},
        headers=officer_headers,
    )
    assert bad_assign.status_code == 422

    # 5. Valid assignment updates SecurityOfficerProfile.current_active_cases
    ok_assign = await client.post(
        "/api/v1/officer/assign",
        json={"officer_id": str(officer.id), "claim_id": claim_id, "notes": "Taking case"},
        headers=officer_headers,
    )
    assert ok_assign.status_code == 201
    prof = (
        await db_session.execute(
            select(SecurityOfficerProfile).where(SecurityOfficerProfile.user_id == officer.id)
        )
    ).scalar_one()
    assert prof.current_active_cases == 1

    # 6. Review claim returns populated item_title and handover_code
    rev_res = await client.patch(
        f"/api/v1/claims/{claim_id}/review",
        json={"status": "approved", "officer_notes": "Verified"},
        headers=officer_headers,
    )
    assert rev_res.status_code == 200
    assert rev_res.json()["item_title"] == "Silver Keyring"
    assert rev_res.json()["handover_code"].startswith("FN-")

    # 7. Staff viewing conversation does NOT mark unread participant message as read,
    #    and blank messages are rejected (422)
    convs = await client.get("/api/v1/messages/conversations", headers=owner_headers)
    conv_id = convs.json()["items"][0]["id"]

    await client.post(
        f"/api/v1/messages/conversations/{conv_id}/messages",
        json={"content": "Hello finder"},
        headers=owner_headers,
    )
    blank_msg = await client.post(
        f"/api/v1/messages/conversations/{conv_id}/messages",
        json={"content": "    "},
        headers=owner_headers,
    )
    assert blank_msg.status_code == 422

    await client.get(f"/api/v1/messages/conversations/{conv_id}/messages", headers=officer_headers)
    msgs_in_db = (
        await db_session.execute(select(Message).where(Message.conversation_id == uuid.UUID(conv_id)))
    ).scalars().all()
    assert all(m.is_read is False for m in msgs_in_db)


@pytest.mark.asyncio
async def test_concurrent_handover_confirm_idempotent_settlement_and_wallet_awards(
    tmp_path: Path,
):
    """Verify concurrent confirm_handover & duplicate settlement/wallet calls award finder once."""
    db_file = tmp_path / "handover_conc.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", connect_args={"timeout": 30})
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    try:
        async with session_factory() as db_session:
            owner = User(
                email="conc_owner@findnest.in",
                password_hash=hash_password("Pass123!"),
                first_name="Conc",
                last_name="Owner",
                role=UserRole.INDIVIDUAL,
                status=AccountStatus.ACTIVE,
                email_verified=True,
            )
            finder = User(
                email="conc_finder@findnest.in",
                password_hash=hash_password("Pass123!"),
                first_name="Conc",
                last_name="Finder",
                role=UserRole.INDIVIDUAL,
                status=AccountStatus.ACTIVE,
                email_verified=True,
            )
            cat = Category(name="ConcCat", slug="conc-cat")
            db_session.add_all([owner, finder, cat])
            await db_session.flush()

            finder_id = finder.id
            db_session.add(UserProfile(user_id=finder_id, trust_score=50, total_recoveries=0))
            lost = Report(
                user_id=owner.id,
                category_id=cat.id,
                type=ReportType.LOST,
                item_name="Camera",
                description="Lost DSLR camera",
                event_date=date.today(),
                state="Telangana",
                district="Hyderabad",
                status=ReportStatus.ACTIVE,
                reward_amount=Decimal("1000.00"),
            )
            found = Report(
                user_id=finder_id,
                category_id=cat.id,
                type=ReportType.FOUND,
                item_name="Camera",
                description="Found DSLR camera",
                event_date=date.today(),
                state="Telangana",
                district="Hyderabad",
                status=ReportStatus.ACTIVE,
            )
            db_session.add_all([lost, found])
            await db_session.flush()

            claim = Claim(
                lost_report_id=lost.id,
                found_report_id=found.id,
                claimant_id=owner.id,
                status=ClaimStatus.APPROVED,
            )
            db_session.add(claim)
            await db_session.flush()
            claim_id = claim.id

            payment = PaymentRecord(
                claim_id=claim_id,
                payer_id=owner.id,
                payee_id=finder_id,
                amount=Decimal("1000.00"),
                currency="INR",
                gateway_order_id="order_conc_1",
                gateway_payment_id="pay_conc_1",
                idempotency_key="idem_conc_1",
                status=PaymentStatus.AUTHORIZED.value,
            )
            handover = HandoverRecord(
                claim_id=claim_id,
                method=HandoverMethod.DIRECT_USER,
                owner_confirmed=True,
                finder_confirmed=False,
                status=HandoverStatus.IN_PROGRESS,
            )
            db_session.add_all([payment, handover])
            await db_session.flush()
            payment_id = payment.id
            handover_id = handover.id
            await db_session.commit()

        async def confirm_once():
            async with session_factory() as s:
                finder_row = (await s.execute(select(User).where(User.id == finder_id))).scalar_one()
                return await HandoverService.confirm_handover(
                    s, handover_id, finder_row, HandoverConfirmRequest(notes="Finder confirms")
                )

        res1, res2 = await asyncio.gather(confirm_once(), confirm_once(), return_exceptions=True)
        assert not (isinstance(res1, Exception) and isinstance(res2, Exception))

        async with session_factory() as s_dup:
            settled_again = await PaymentService.release_settlement(s_dup, claim_id)
            assert settled_again is None
            await WalletService.award_reputation_and_credits(
                s_dup,
                user_id=finder_id,
                points=25,
                credit_amount=Decimal("0.00"),
                reason="Duplicate recovery attempt",
                reference_type="handover_recovery",
                reference_id=handover_id,
            )
            await WalletService.award_reputation_and_credits(
                s_dup,
                user_id=finder_id,
                points=50,
                credit_amount=Decimal("1000.00"),
                reason="Duplicate reward settlement attempt",
                reference_type="payment_reward",
                reference_id=payment_id,
            )

        async with session_factory() as check_s:
            pay_row = (await check_s.execute(select(PaymentRecord).where(PaymentRecord.id == payment_id))).scalar_one()
            assert pay_row.status == PaymentStatus.SETTLED.value
            recoveries = (
                await check_s.execute(select(RecoveryRecord).where(RecoveryRecord.claim_id == claim_id))
            ).scalars().all()
            assert len(recoveries) == 1

            credit_txs = (
                await check_s.execute(
                    select(CreditTransaction).where(
                        CreditTransaction.reference_type == "payment_reward",
                        CreditTransaction.reference_id == payment_id,
                    )
                )
            ).scalars().all()
            assert len(credit_txs) == 1
            assert credit_txs[0].amount == Decimal("1000.00")

            rep_handover_rows = (
                await check_s.execute(
                    select(ReputationHistory).where(
                        ReputationHistory.user_id == finder_id,
                        ReputationHistory.reference_type == "handover_recovery",
                        ReputationHistory.reference_id == handover_id,
                    )
                )
            ).scalars().all()
            assert len(rep_handover_rows) == 1

            rep_reward_rows = (
                await check_s.execute(
                    select(ReputationHistory).where(
                        ReputationHistory.user_id == finder_id,
                        ReputationHistory.reference_type == "payment_reward",
                        ReputationHistory.reference_id == payment_id,
                    )
                )
            ).scalars().all()
            assert len(rep_reward_rows) == 1

            account = (await check_s.execute(select(CreditAccount).where(CreditAccount.user_id == finder_id))).scalar_one()
            assert account.balance == Decimal("1000.00")
            assert account.total_earned == Decimal("1000.00")

            profile = (await check_s.execute(select(UserProfile).where(UserProfile.user_id == finder_id))).scalar_one()
            assert profile.trust_score == Decimal("100.00")
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_concurrent_reward_orders_and_duplicate_verify_prevention(
    client: AsyncClient, db_session: AsyncSession
):
    """Verify two orders cannot both become authorized for one claim, while failed orders allow retry."""
    owner = User(
        email="dup_pay_owner@findnest.in", password_hash=hash_password("Pass123!"),
        first_name="DupPay", last_name="Owner", role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE, email_verified=True,
    )
    finder = User(
        email="dup_pay_finder@findnest.in", password_hash=hash_password("Pass123!"),
        first_name="DupPay", last_name="Finder", role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE, email_verified=True,
    )
    cat = Category(name="DupPayCat", slug="dup-pay-cat")
    db_session.add_all([owner, finder, cat])
    await db_session.flush()

    lost = Report(
        user_id=owner.id, category_id=cat.id, type=ReportType.LOST,
        item_name="Headphones", description="Lost wireless headphones",
        event_date=date.today(), state="Telangana", district="Hyderabad",
        status=ReportStatus.ACTIVE, reward_amount=Decimal("400.00"),
    )
    found = Report(
        user_id=finder.id, category_id=cat.id, type=ReportType.FOUND,
        item_name="Headphones", description="Found wireless headphones",
        event_date=date.today(), state="Telangana", district="Hyderabad",
        status=ReportStatus.ACTIVE,
    )
    db_session.add_all([lost, found])
    await db_session.flush()

    claim = Claim(
        lost_report_id=lost.id, found_report_id=found.id,
        claimant_id=owner.id, status=ClaimStatus.APPROVED,
    )
    db_session.add(claim)
    await db_session.flush()
    claim_id = claim.id
    await db_session.commit()

    owner_headers = {"Authorization": f"Bearer {create_access_token(str(owner.id))}"}
    o1 = await client.post("/api/v1/payments/orders", json={"claim_id": str(claim_id), "amount": 400.00}, headers=owner_headers)
    o2 = await client.post("/api/v1/payments/orders", json={"claim_id": str(claim_id), "amount": 400.00}, headers=owner_headers)
    assert o1.status_code == 201 and o2.status_code == 201
    oid1 = o1.json()["order_id"]
    # Second order-creation call reuses the existing active CREATED order cleanly
    assert o2.json()["order_id"] == oid1

    # Also test sibling CREATED order present in DB cannot become authorized once oid1 is authorized
    oid_sibling = "order_sibling_dup_1"
    db_session.add(
        PaymentRecord(
            claim_id=claim_id,
            payer_id=owner.id,
            payee_id=finder.id,
            amount=Decimal("400.00"),
            currency="INR",
            gateway_order_id=oid_sibling,
            idempotency_key="idem_sibling_dup_1",
            status=PaymentStatus.CREATED.value,
        )
    )
    await db_session.commit()

    with patch.object(settings, "APP_ENV", "production"), patch.object(settings, "RAZORPAY_KEY_SECRET", ""):
        fail_prod = await client.post(
            "/api/v1/payments/verify",
            json={"razorpay_order_id": oid1, "razorpay_payment_id": "pay_mock_prod", "razorpay_signature": "mock_sig"},
            headers=owner_headers,
        )
        assert fail_prod.status_code == 503

    with patch.object(settings, "RAZORPAY_KEY_SECRET", "test_hmac_secret"):
        sig1 = hmac.new(b"test_hmac_secret", f"{oid1}|pay_1".encode(), hashlib.sha256).hexdigest()
        sig_sib = hmac.new(b"test_hmac_secret", f"{oid_sibling}|pay_2".encode(), hashlib.sha256).hexdigest()

        v1 = await client.post(
            "/api/v1/payments/verify",
            json={"razorpay_order_id": oid1, "razorpay_payment_id": "pay_1", "razorpay_signature": sig1},
            headers=owner_headers,
        )
        assert v1.status_code == 200
        assert v1.json()["status"] == PaymentStatus.AUTHORIZED.value

        v_sib = await client.post(
            "/api/v1/payments/verify",
            json={"razorpay_order_id": oid_sibling, "razorpay_payment_id": "pay_2", "razorpay_signature": sig_sib},
            headers=owner_headers,
        )
        assert v_sib.status_code == 400

    # Re-creating an order when AUTHORIZED exists rejects with 409 (not misleading 201), keeping 1 AUTHORIZED row
    o3 = await client.post("/api/v1/payments/orders", json={"claim_id": str(claim_id), "amount": 400.00}, headers=owner_headers)
    assert o3.status_code == 409
    auth_rows = (
        await db_session.execute(
            select(PaymentRecord).where(
                PaymentRecord.claim_id == claim_id,
                PaymentRecord.status == PaymentStatus.AUTHORIZED.value,
            )
        )
    ).scalars().all()
    assert len(auth_rows) == 1

    # Re-creating an order when CAPTURED exists also rejects with 409
    auth_rows[0].status = PaymentStatus.CAPTURED.value
    await db_session.commit()
    o_cap = await client.post("/api/v1/payments/orders", json={"claim_id": str(claim_id), "amount": 400.00}, headers=owner_headers)
    assert o_cap.status_code == 409

    # Retry after CANCELLED payment succeeds cleanly
    lost_cancel = Report(
        user_id=owner.id, category_id=cat.id, type=ReportType.LOST,
        item_name="Charger", description="Lost USB-C charger",
        event_date=date.today(), state="Telangana", district="Hyderabad",
        status=ReportStatus.ACTIVE, reward_amount=Decimal("250.00"),
    )
    db_session.add(lost_cancel)
    await db_session.flush()
    claim_cancel = Claim(
        lost_report_id=lost_cancel.id, found_report_id=found.id,
        claimant_id=owner.id, status=ClaimStatus.APPROVED,
    )
    db_session.add(claim_cancel)
    await db_session.flush()
    db_session.add(
        PaymentRecord(
            claim_id=claim_cancel.id, payer_id=owner.id, payee_id=finder.id,
            amount=Decimal("250.00"), currency="INR",
            gateway_order_id="order_cancelled_prev", idempotency_key="idem_cancelled_prev",
            status=PaymentStatus.CANCELLED.value,
        )
    )
    await db_session.commit()
    cancel_retry = await client.post(
        "/api/v1/payments/orders",
        json={"claim_id": str(claim_cancel.id), "amount": 250.00},
        headers=owner_headers,
    )
    assert cancel_retry.status_code == 201

    lost_retry = Report(
        user_id=owner.id, category_id=cat.id, type=ReportType.LOST,
        item_name="Speaker", description="Lost BT speaker",
        event_date=date.today(), state="Telangana", district="Hyderabad",
        status=ReportStatus.ACTIVE, reward_amount=Decimal("300.00"),
    )
    db_session.add(lost_retry)
    await db_session.flush()
    claim_retry = Claim(
        lost_report_id=lost_retry.id, found_report_id=found.id,
        claimant_id=owner.id, status=ClaimStatus.APPROVED,
    )
    db_session.add(claim_retry)
    await db_session.flush()
    db_session.add(
        PaymentRecord(
            claim_id=claim_retry.id, payer_id=owner.id, payee_id=finder.id,
            amount=Decimal("300.00"), currency="INR",
            gateway_order_id="order_failed_prev", idempotency_key="idem_failed_prev",
            status=PaymentStatus.FAILED.value,
        )
    )
    await db_session.commit()

    retry_order = await client.post(
        "/api/v1/payments/orders",
        json={"claim_id": str(claim_retry.id), "amount": 300.00},
        headers=owner_headers,
    )
    assert retry_order.status_code == 201
    retry_oid = retry_order.json()["order_id"]
    with patch.object(settings, "RAZORPAY_KEY_SECRET", "test_hmac_secret"):
        retry_sig = hmac.new(b"test_hmac_secret", f"{retry_oid}|pay_retry".encode(), hashlib.sha256).hexdigest()
        retry_verify = await client.post(
            "/api/v1/payments/verify",
            json={"razorpay_order_id": retry_oid, "razorpay_payment_id": "pay_retry", "razorpay_signature": retry_sig},
            headers=owner_headers,
        )
        assert retry_verify.status_code == 200


@pytest.mark.asyncio
async def test_admin_create_officer_rejects_unverified_and_preserves_verified(
    client: AsyncClient, db_session: AsyncSession
):
    """Verify promoting an unverified citizen is rejected without flipping email_verified, while verified promotion & new provisioning succeed."""
    admin = User(
        email="promo_admin@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Promo",
        last_name="Admin",
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    unverified_citizen = User(
        email="unverified_citizen@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Unverified",
        last_name="Citizen",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=False,
    )
    suspended_verified = User(
        email="suspended_citizen@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Suspended",
        last_name="Citizen",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.SUSPENDED,
        email_verified=True,
    )
    verified_citizen = User(
        email="verified_citizen@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Verified",
        last_name="Citizen",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    db_session.add_all([admin, unverified_citizen, suspended_verified, verified_citizen])
    await db_session.flush()
    unverified_id = unverified_citizen.id
    verified_id = verified_citizen.id
    await db_session.commit()

    admin_headers = {"Authorization": f"Bearer {create_access_token(str(admin.id))}"}

    # 1. Unverified existing user CANNOT be promoted (and email_verified stays False)
    bad_promo = await client.post(
        "/api/v1/admin/officers",
        json={
            "email": "unverified_citizen@findnest.in",
            "password": "UnusedPromoPassword1!",
            "first_name": "Unverified",
            "last_name": "Citizen",
            "station": "Main Hub",
            "badge_number": "BADGE-UNV-1",
        },
        headers=admin_headers,
    )
    assert bad_promo.status_code == 400
    db_session.expire_all()
    unv_row = (await db_session.execute(select(User).where(User.id == unverified_id))).scalar_one()
    assert unv_row.role == UserRole.INDIVIDUAL
    assert unv_row.email_verified is False

    # 2. Suspended verified user CANNOT be promoted
    susp_promo = await client.post(
        "/api/v1/admin/officers",
        json={
            "email": "suspended_citizen@findnest.in",
            "password": "UnusedPromoPassword1!",
            "first_name": "Suspended",
            "last_name": "Citizen",
            "station": "Main Hub",
            "badge_number": "BADGE-SUSP-1",
        },
        headers=admin_headers,
    )
    assert susp_promo.status_code == 400

    # 3. Verified active citizen CAN be promoted, retains email_verified=True, and accesses officer endpoints
    ok_promo = await client.post(
        "/api/v1/admin/officers",
        json={
            "email": "verified_citizen@findnest.in",
            "password": "UnusedPromoPassword1!",
            "first_name": "Verified",
            "last_name": "Citizen",
            "badge_number": "BADGE-VER-1",
            "station": "Secunderabad Hub",
            "district": "Hyderabad",
        },
        headers=admin_headers,
    )
    assert ok_promo.status_code == 201
    db_session.expire_all()
    ver_row = (await db_session.execute(select(User).where(User.id == verified_id))).scalar_one()
    assert ver_row.role == UserRole.SECURITY_OFFICER
    assert ver_row.email_verified is True

    promoted_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "verified_citizen@findnest.in", "password": "Pass123!"},
    )
    assert promoted_login.status_code == 200
    promoted_headers = {"Authorization": f"Bearer {promoted_login.json()['access_token']}"}
    assert (await client.get("/api/v1/officer/dashboard", headers=promoted_headers)).status_code == 200

    # 4. Provisioning an unregistered email directly is REJECTED (never mints fake email_verified=True)
    new_off = await client.post(
        "/api/v1/admin/officers",
        json={
            "email": "brand_new_officer@findnest.in",
            "password": "OfficerPassword123!",
            "first_name": "Brand",
            "last_name": "Officer",
            "badge_number": "BADGE-NEW-1",
            "station": "Cyberabad Hub",
        },
        headers=admin_headers,
    )
    assert new_off.status_code == 400
    db_session.expire_all()
    new_row = (await db_session.execute(select(User).where(User.email == "brand_new_officer@findnest.in"))).scalar_one_or_none()
    assert new_row is None


@pytest.mark.asyncio
async def test_officer_dashboard_active_case_count_tracks_assignments_and_reviews(
    client: AsyncClient, db_session: AsyncSession
):
    """Verify OfficerService.get_dashboard_summary derives current_active_cases from DB and ClaimService keeps profile synced."""
    officer = User(
        email="dash_officer@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Dash",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    owner = User(
        email="dash_owner@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Dash",
        last_name="Owner",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    finder = User(
        email="dash_finder@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Dash",
        last_name="Finder",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat = Category(name="DashCat", slug="dash-cat")
    db_session.add_all([officer, owner, finder, cat])
    await db_session.flush()
    db_session.add(
        SecurityOfficerProfile(
            user_id=officer.id,
            badge_number="BADGE-DASH-1",
            current_active_cases=0,
        )
    )

    l1 = Report(
        user_id=owner.id, category_id=cat.id, type=ReportType.LOST,
        item_name="Bag 1", description="Lost backpack 1",
        event_date=date.today(), state="Telangana", district="Hyderabad", status=ReportStatus.ACTIVE,
    )
    f1 = Report(
        user_id=finder.id, category_id=cat.id, type=ReportType.FOUND,
        item_name="Bag 1", description="Found backpack 1",
        event_date=date.today(), state="Telangana", district="Hyderabad", status=ReportStatus.ACTIVE,
    )
    l2 = Report(
        user_id=owner.id, category_id=cat.id, type=ReportType.LOST,
        item_name="Bag 2", description="Lost backpack 2",
        event_date=date.today(), state="Telangana", district="Hyderabad", status=ReportStatus.ACTIVE,
    )
    f2 = Report(
        user_id=finder.id, category_id=cat.id, type=ReportType.FOUND,
        item_name="Bag 2", description="Found backpack 2",
        event_date=date.today(), state="Telangana", district="Hyderabad", status=ReportStatus.ACTIVE,
    )
    db_session.add_all([l1, f1, l2, f2])
    await db_session.flush()

    c1 = Claim(lost_report_id=l1.id, found_report_id=f1.id, claimant_id=owner.id, status=ClaimStatus.PENDING)
    c2 = Claim(lost_report_id=l2.id, found_report_id=f2.id, claimant_id=owner.id, status=ClaimStatus.PENDING)
    db_session.add_all([c1, c2])
    await db_session.flush()
    officer_id = officer.id
    c1_id = c1.id
    c2_id = c2.id
    await db_session.commit()

    officer_headers = {"Authorization": f"Bearer {create_access_token(str(officer_id))}"}

    # Assign both claims to officer
    for cid in (c1_id, c2_id):
        res = await client.post(
            "/api/v1/officer/assign",
            json={"officer_id": str(officer_id), "claim_id": str(cid)},
            headers=officer_headers,
        )
        assert res.status_code == 201

    dash2 = await client.get("/api/v1/officer/dashboard", headers=officer_headers)
    assert dash2.status_code == 200
    assert dash2.json()["current_active_cases"] == 2

    # Approve c1 -> active count drops to 1
    rev1 = await client.patch(
        f"/api/v1/claims/{c1_id}/review",
        json={"status": "approved", "officer_notes": "Match verified"},
        headers=officer_headers,
    )
    assert rev1.status_code == 200

    dash1 = await client.get("/api/v1/officer/dashboard", headers=officer_headers)
    assert dash1.status_code == 200
    assert dash1.json()["current_active_cases"] == 1

    # Reject c2 -> active count drops to 0
    rev2 = await client.patch(
        f"/api/v1/claims/{c2_id}/review",
        json={"status": "rejected", "officer_notes": "Mismatch"},
        headers=officer_headers,
    )
    assert rev2.status_code == 200

    dash0 = await client.get("/api/v1/officer/dashboard", headers=officer_headers)
    assert dash0.status_code == 200
    assert dash0.json()["current_active_cases"] == 0

    db_session.expire_all()
    prof = (
        await db_session.execute(select(SecurityOfficerProfile).where(SecurityOfficerProfile.user_id == officer_id))
    ).scalar_one()
    assert prof.current_active_cases == 0

    # Even if cached column drifts, dashboard returns DB-derived count
    prof.current_active_cases = 99
    await db_session.commit()
    dash_recomputed = await client.get("/api/v1/officer/dashboard", headers=officer_headers)
    assert dash_recomputed.status_code == 200
    assert dash_recomputed.json()["current_active_cases"] == 0

