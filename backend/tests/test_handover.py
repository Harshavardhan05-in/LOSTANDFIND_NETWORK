"""
FindNest Handover & Recovery Workflows Integration Tests.

Tests safe locations, handover scheduling, dual-party confirmation, recovery record
creation, status transitions, and dispute handling.
"""

from datetime import date
from decimal import Decimal
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.models.category import Category
from app.models.claim import Claim, ClaimStatus
from app.models.handover import HandoverMethod, HandoverStatus
from app.models.report import Report, ReportStatus, ReportType
from app.models.user import AccountStatus, User, UserRole


@pytest.mark.asyncio
async def test_safe_handover_spots(client: AsyncClient):
    """Test retrieving safe handover meeting locations."""
    response = await client.get("/api/v1/handover/safe-spots")
    assert response.status_code == 200
    spots = response.json()
    assert len(spots) >= 3
    assert any(s["name"] == "Cyberabad Police Commissionerate" for s in spots)

    # Filter by state
    tg_response = await client.get("/api/v1/handover/safe-spots?state=Telangana")
    assert tg_response.status_code == 200
    tg_spots = tg_response.json()
    assert all(s["state"] == "Telangana" for s in tg_spots)


@pytest.mark.asyncio
async def test_handover_lifecycle_and_dual_party_recovery(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """Test full handover schedule -> dual confirmation -> recovery lifecycle."""
    # 1. Setup Users
    owner = User(
        email="owner_h@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Owner",
        last_name="User",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    finder = User(
        email="finder_h@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Finder",
        last_name="User",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    officer = User(
        email="officer_h@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Handover",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    category = Category(
        name="Electronics",
        slug="electronics-handover",
        description="Electronic gadgets",
    )
    db_session.add_all([owner, finder, officer, category])
    await db_session.commit()

    owner_token = create_access_token(owner.id)
    finder_token = create_access_token(finder.id)
    officer_token = create_access_token(officer.id)

    owner_headers = {"Authorization": f"Bearer {owner_token}"}
    finder_headers = {"Authorization": f"Bearer {finder_token}"}
    officer_headers = {"Authorization": f"Bearer {officer_token}"}

    # 2. Setup Lost and Found Reports
    lost_report = Report(
        user_id=owner.id,
        category_id=category.id,
        type=ReportType.LOST,
        item_name="Black HP Spectre Laptop",
        description="Lost at Hyderabad Airport lounge",
        brand="HP",
        color="Black",
        event_date=date(2026, 11, 1),
        state="Telangana",
        district="Rangareddy",
        city="Shamshabad",
        status=ReportStatus.ACTIVE,
    )
    found_report = Report(
        user_id=finder.id,
        category_id=category.id,
        type=ReportType.FOUND,
        item_name="Black HP Laptop",
        description="Found at Hyderabad Airport terminal",
        brand="HP",
        color="Black",
        event_date=date(2026, 11, 1),
        state="Telangana",
        district="Rangareddy",
        city="Shamshabad",
        status=ReportStatus.ACTIVE,
    )
    db_session.add_all([lost_report, found_report])
    await db_session.commit()

    # 3. Create approved claim
    claim = Claim(
        found_report_id=found_report.id,
        lost_report_id=lost_report.id,
        claimant_id=owner.id,
        status=ClaimStatus.APPROVED,
    )
    db_session.add(claim)
    await db_session.commit()

    # 4. Owner schedules handover meeting
    sched_payload = {
        "claim_id": str(claim.id),
        "method": HandoverMethod.DIRECT_USER.value,
        "scheduled_date": "2026-11-05",
        "scheduled_time": "14:30:00",
        "location_description": "Cyberabad Police Commissionerate Visitor Gate",
        "notes": "Will meet at the main reception desk at 2:30 PM",
    }
    sched_res = await client.post(
        "/api/v1/handover/schedule", json=sched_payload, headers=owner_headers
    )
    assert sched_res.status_code == 201, sched_res.text
    handover = sched_res.json()
    handover_id = handover["id"]
    assert handover["status"] == HandoverStatus.SCHEDULED.value
    assert handover["owner_confirmed"] is False
    assert handover["finder_confirmed"] is False

    # 5. Finder confirms handover first
    confirm_finder = await client.post(
        f"/api/v1/handover/{handover_id}/confirm",
        json={"notes": "Handed over device to claimant after identity verification."},
        headers=finder_headers,
    )
    assert confirm_finder.status_code == 200, confirm_finder.text
    finder_data_res = confirm_finder.json()
    assert finder_data_res["success"] is True
    assert finder_data_res["finder_confirmed"] is True
    assert finder_data_res["owner_confirmed"] is False
    assert finder_data_res["status"] == HandoverStatus.IN_PROGRESS.value
    assert finder_data_res["recovery_id"] is None

    # 6. Owner confirms handover
    confirm_owner = await client.post(
        f"/api/v1/handover/{handover_id}/confirm",
        json={"notes": "Received laptop in excellent working condition. Thank you!"},
        headers=owner_headers,
    )
    assert confirm_owner.status_code == 200, confirm_owner.text
    owner_data_res = confirm_owner.json()
    assert owner_data_res["success"] is True
    assert owner_data_res["owner_confirmed"] is True
    assert owner_data_res["finder_confirmed"] is True
    assert owner_data_res["status"] == HandoverStatus.COMPLETED.value
    assert owner_data_res["recovery_id"] is not None

    # 7. Verify Reports status transitioned to RECOVERED
    get_lost = await client.get(f"/api/v1/reports/{lost_report.id}", headers=owner_headers)
    assert get_lost.status_code == 200
    assert get_lost.json()["status"] == "recovered"

    # 8. Verify User handovers list
    list_res = await client.get("/api/v1/handover", headers=owner_headers)
    assert list_res.status_code == 200
    assert len(list_res.json()) >= 1


@pytest.mark.asyncio
async def test_handover_dispute_workflow(
    client: AsyncClient,
    db_session: AsyncSession,
):
    """Test dispute raising when handover fails or has issues."""
    # Setup users
    owner = User(
        email="owner_disp@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Owner",
        last_name="Dispute",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    finder = User(
        email="finder_disp@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Finder",
        last_name="Dispute",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    category = Category(
        name="Phones",
        slug="phones-disp",
    )
    db_session.add_all([owner, finder, category])
    await db_session.commit()

    owner_token = create_access_token(owner.id)
    owner_headers = {"Authorization": f"Bearer {owner_token}"}

    lost_report = Report(
        user_id=owner.id,
        category_id=category.id,
        type=ReportType.LOST,
        item_name="iPhone 15 Pro",
        description="Lost gold phone",
        event_date=date(2026, 11, 1),
        state="Telangana",
        district="Hyderabad",
        status=ReportStatus.ACTIVE,
    )
    found_report = Report(
        user_id=finder.id,
        category_id=category.id,
        type=ReportType.FOUND,
        item_name="iPhone",
        description="Found gold phone",
        event_date=date(2026, 11, 1),
        state="Telangana",
        district="Hyderabad",
        status=ReportStatus.ACTIVE,
    )
    db_session.add_all([lost_report, found_report])
    await db_session.commit()

    claim = Claim(
        found_report_id=found_report.id,
        lost_report_id=lost_report.id,
        claimant_id=owner.id,
        status=ClaimStatus.APPROVED,
    )
    db_session.add(claim)
    await db_session.commit()

    # Schedule handover
    sched_res = await client.post(
        "/api/v1/handover/schedule",
        json={"claim_id": str(claim.id), "method": HandoverMethod.DIRECT_USER.value},
        headers=owner_headers,
    )
    assert sched_res.status_code == 201
    handover_id = sched_res.json()["id"]

    # Owner raises dispute
    dispute_payload = {
        "description": "Counterparty brought an iPhone 14 instead of the claimed iPhone 15 Pro. Wrong item entirely.",
    }
    disp_res = await client.post(
        f"/api/v1/handover/{handover_id}/dispute",
        json=dispute_payload,
        headers=owner_headers,
    )
    assert disp_res.status_code == 201, disp_res.text
    dispute_data = disp_res.json()
    assert dispute_data["type"] == "handover_dispute"
    assert dispute_data["status"] == "open"

    # Verify handover status changed to disputed
    get_h = await client.get(f"/api/v1/handover/{handover_id}", headers=owner_headers)
    assert get_h.status_code == 200
    assert get_h.json()["status"] == HandoverStatus.DISPUTED.value
