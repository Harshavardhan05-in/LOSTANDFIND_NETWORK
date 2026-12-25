"""
FindNest Complete Functionality Audit - End-to-End Workflow Verification Suite.

Tests Workflows A, B, C, D, and E across Super Admin, Security Officer, and Individual Users.
"""

from datetime import date
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.security import create_access_token, hash_password
from app.models.category import Category
from app.models.claim import Claim, ClaimStatus
from app.models.report import Report, ReportStatus, ReportType
from app.models.user import AccountStatus, User, UserRole


async def get_or_create_category(db_session: AsyncSession) -> Category:
    """Ensure a standard Electronics category exists."""
    result = await db_session.execute(select(Category).filter_by(slug="electronics"))
    cat = result.scalar_one_or_none()
    if not cat:
        cat = Category(
            name="Electronics & Gadgets",
            slug="electronics",
            icon="Laptop",
            description="Phones, laptops, chargers, headphones",
            display_order=1,
            is_active=True,
        )
        db_session.add(cat)
        await db_session.commit()
        await db_session.refresh(cat)
    return cat


@pytest.mark.asyncio
async def test_workflow_a_lost_reporting_and_matching(
    client: AsyncClient, db_session: AsyncSession
):
    """
    Workflow A:
    1. Register user A.
    2. Login user A.
    3. Update user profile.
    4. Submit Lost report.
    5. Query my-matches (verifies route exists, returns 200 OK with paginated structure).
    6. Query my-reports (verifies query parameter schema, returns 200 OK with paginated structure).
    """
    cat = await get_or_create_category(db_session)

    # 1. Register User A
    reg_payload = {
        "email": "user_a@findnest.in",
        "password": "Password123!",
        "first_name": "Arjun",
        "last_name": "Reddy",
        "phone": "+919876543210",
        "role": "individual",
    }
    reg_res = await client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 201, reg_res.text

    # 2. Login User A
    login_payload = {
        "email": "user_a@findnest.in",
        "password": "Password123!",
    }
    login_res = await client.post("/api/v1/auth/login", json=login_payload)
    assert login_res.status_code == 200, login_res.text
    token_a = login_res.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # 3. Update User Profile
    profile_update = {
        "first_name": "Arjun",
        "last_name": "Kumar",
        "phone": "+919876543210",
        "district": "Hyderabad",
        "state": "Telangana",
    }
    prof_res = await client.put("/api/v1/users/me", json=profile_update, headers=headers_a)
    assert prof_res.status_code == 200, prof_res.text
    assert prof_res.json()["first_name"] == "Arjun"
    assert prof_res.json()["last_name"] == "Kumar"

    # 4. Submit Lost Report
    lost_payload = {
        "item_name": "Space Black MacBook Pro 16",
        "description": "MacBook Pro M3 Max space black with react stickers on cover left at library cafe",
        "category_id": str(cat.id),
        "type": "lost",
        "district": "Hyderabad",
        "state": "Telangana",
        "event_date": str(date.today()),
        "color": "Space Black",
        "brand": "Apple",
    }
    lost_res = await client.post("/api/v1/reports/", json=lost_payload, headers=headers_a)
    assert lost_res.status_code == 201, lost_res.text
    lost_data = lost_res.json()
    assert lost_data["item_name"] == "Space Black MacBook Pro 16"
    assert lost_data["type"] == "lost"

    # 5. Query matching endpoint (my-matches?limit=5)
    match_res = await client.get("/api/v1/matching/my-matches?limit=5", headers=headers_a)
    assert match_res.status_code == 200, match_res.text
    match_data = match_res.json()
    assert "items" in match_data

    # 6. Query my-reports endpoint (my-reports?limit=5)
    my_reports_res = await client.get("/api/v1/reports/my-reports?limit=5", headers=headers_a)
    assert my_reports_res.status_code == 200, my_reports_res.text
    my_reports_data = my_reports_res.json()
    assert my_reports_data["total"] >= 1
    assert len(my_reports_data["items"]) >= 1


@pytest.mark.asyncio
async def test_workflow_b_found_item_match_claim_and_handover(
    client: AsyncClient, db_session: AsyncSession
):
    """
    Workflow B:
    1. Register user B (Finder).
    2. User B submits Found report matching User A's item.
    3. Verify automatic AI match & notification generated for User A.
    4. User A submits Claim on found report.
    5. Officer reviews and approves Claim.
    6. Verify unlocked messaging and claim approval.
    """
    cat = await get_or_create_category(db_session)

    # Create User A (Owner)
    owner = User(
        email="owner_b@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Owner",
        last_name="Test",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    # Create Officer
    officer = User(
        email="officer_b@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Security",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    db_session.add_all([owner, officer])
    await db_session.commit()
    await db_session.refresh(owner)
    await db_session.refresh(officer)

    token_owner = create_access_token(owner.id)
    headers_owner = {"Authorization": f"Bearer {token_owner}"}
    token_officer = create_access_token(officer.id)
    headers_officer = {"Authorization": f"Bearer {token_officer}"}

    # User A (Owner) reports Lost item
    lost_report = Report(
        user_id=owner.id,
        category_id=cat.id,
        type=ReportType.LOST,
        item_name="Midnight Blue Backpack",
        description="Samsonite blue backpack with laptop and notebook inside",
        district="Hyderabad",
        state="Telangana",
        event_date=date.today(),
        status=ReportStatus.ACTIVE,
    )
    db_session.add(lost_report)
    await db_session.commit()
    await db_session.refresh(lost_report)

    # 1. Register Finder (User B)
    reg_b = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "finder_b@findnest.in",
            "password": "Password123!",
            "first_name": "Bhavani",
            "last_name": "Shankar",
            "role": "individual",
        },
    )
    assert reg_b.status_code == 201
    login_b = await client.post(
        "/api/v1/auth/login",
        json={"email": "finder_b@findnest.in", "password": "Password123!"},
    )
    token_finder = login_b.json()["access_token"]
    headers_finder = {"Authorization": f"Bearer {token_finder}"}

    # 2. User B submits Found report
    found_payload = {
        "item_name": "Samsonite Blue Backpack",
        "description": "Found blue backpack left at engineering seminar hall seat 4B",
        "category_id": str(cat.id),
        "type": "found",
        "district": "Hyderabad",
        "state": "Telangana",
        "event_date": str(date.today()),
    }
    found_res = await client.post("/api/v1/reports/", json=found_payload, headers=headers_finder)
    assert found_res.status_code == 201, found_res.text
    found_data = found_res.json()
    found_id = found_data["id"]

    # 3. Verify notification was created for Owner
    notif_res = await client.get("/api/v1/notifications/", headers=headers_owner)
    assert notif_res.status_code == 200
    notif_data = notif_res.json()
    items = notif_data["items"]
    assert len(items) >= 1
    assert any("match" in n["title"].lower() or "match" in n["message"].lower() for n in items)

    # 4. User A submits Claim for this found report
    claim_payload = {
        "lost_report_id": str(lost_report.id),
        "found_report_id": found_id,
        "evidence": [
            {
                "evidence_type": "receipt",
                "description": "Original purchase invoice for Samsonite backpack",
            }
        ],
        "answers": [],
    }
    claim_res = await client.post("/api/v1/claims/", json=claim_payload, headers=headers_owner)
    assert claim_res.status_code == 201, claim_res.text
    claim_data = claim_res.json()
    claim_id = claim_data["id"]

    # 5. Officer reviews and approves the claim
    review_payload = {
        "status": "approved",
        "officer_notes": "Verified receipt matches serial number on found backpack.",
    }
    review_res = await client.patch(
        f"/api/v1/claims/{claim_id}/review",
        json=review_payload,
        headers=headers_officer,
    )
    assert review_res.status_code == 200, review_res.text
    reviewed_claim = review_res.json()
    assert reviewed_claim["status"] == "approved"

    # 6. Verify conversation is unlocked between Owner and Finder
    conv_res = await client.get("/api/v1/messages/conversations", headers=headers_owner)
    assert conv_res.status_code == 200
    conv_data = conv_res.json()
    assert conv_data["total"] >= 1


@pytest.mark.asyncio
async def test_workflow_c_super_admin_officer_management(
    client: AsyncClient, db_session: AsyncSession
):
    """
    Workflow C:
    1. Super Admin logs in.
    2. Super Admin adds new Security Officer.
    3. New Officer logs in.
    4. Officer views cases workbench.
    5. Officer updates duty status.
    """
    admin = User(
        email="admin_c@findnest.in",
        password_hash=hash_password("AdminPass123!"),
        first_name="Admin",
        last_name="Super",
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    verified_candidate = User(
        email="campus_officer_c@findnest.in",
        password_hash=hash_password("OfficerPassword123!"),
        first_name="Ramesh",
        last_name="Venkatesh",
        phone="+919876543211",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    db_session.add_all([admin, verified_candidate])
    await db_session.commit()
    await db_session.refresh(admin)

    admin_token = create_access_token(admin.id)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # 1. Super Admin accredits/promotes verified user as Security Officer
    officer_payload = {
        "email": "campus_officer_c@findnest.in",
        "password": "OfficerPassword123!",
        "first_name": "Ramesh",
        "last_name": "Venkatesh",
        "phone": "+919876543211",
        "badge_number": "SEC-8899",
        "station": "Campus North Station",
        "district": "Hyderabad",
        "state": "Telangana",
    }
    create_off_res = await client.post(
        "/api/v1/admin/officers",
        json=officer_payload,
        headers=admin_headers,
    )
    assert create_off_res.status_code == 201, create_off_res.text
    officer_res_data = create_off_res.json()
    assert officer_res_data["badge_number"] == "SEC-8899"
    assert officer_res_data["station"] == "Campus North Station"

    # 2. Officer logs in
    off_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "campus_officer_c@findnest.in", "password": "OfficerPassword123!"},
    )
    assert off_login.status_code == 200, off_login.text
    off_token = off_login.json()["access_token"]
    off_headers = {"Authorization": f"Bearer {off_token}"}

    # 3. Officer views cases workbench
    cases_res = await client.get("/api/v1/officer/cases", headers=off_headers)
    assert cases_res.status_code == 200, cases_res.text
    assert isinstance(cases_res.json(), list)

    # 4. Officer updates duty status
    duty_res = await client.post(
        "/api/v1/officer/duty",
        json={"is_available": True},
        headers=off_headers,
    )
    assert duty_res.status_code == 200, duty_res.text
    assert duty_res.json()["is_available"] is True


@pytest.mark.asyncio
async def test_workflow_d_user_suspension_and_access_enforcement(
    client: AsyncClient, db_session: AsyncSession
):
    """
    Workflow D:
    1. Super Admin suspends user.
    2. Suspended user receives 403 Forbidden on protected routes.
    3. Super Admin unsuspends user.
    4. Access is restored (200 OK).
    """
    admin = User(
        email="admin_d@findnest.in",
        password_hash=hash_password("AdminPass123!"),
        first_name="Admin",
        last_name="Super",
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    target_user = User(
        email="suspect_d@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Target",
        last_name="User",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    db_session.add_all([admin, target_user])
    await db_session.commit()
    await db_session.refresh(admin)
    await db_session.refresh(target_user)

    admin_token = create_access_token(admin.id)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    user_token = create_access_token(target_user.id)
    user_headers = {"Authorization": f"Bearer {user_token}"}

    # Verify user can access profile initially
    init_res = await client.get("/api/v1/users/me", headers=user_headers)
    assert init_res.status_code == 200

    # 1. Super Admin suspends the user
    suspend_res = await client.put(
        f"/api/v1/admin/users/{target_user.id}",
        json={"status": "suspended", "reason": "Violating platform terms"},
        headers=admin_headers,
    )
    assert suspend_res.status_code == 200, suspend_res.text
    assert suspend_res.json()["status"] == "suspended"

    # 2. Suspended user attempts access -> receives 403 Forbidden
    blocked_res = await client.get("/api/v1/users/me", headers=user_headers)
    assert blocked_res.status_code == 403, blocked_res.text
    assert "suspended" in blocked_res.json()["detail"].lower()

    # 3. Super Admin unsuspends the user
    unsuspend_res = await client.put(
        f"/api/v1/admin/users/{target_user.id}",
        json={"status": "active", "reason": "Account restored after appeal"},
        headers=admin_headers,
    )
    assert unsuspend_res.status_code == 200, unsuspend_res.text
    assert unsuspend_res.json()["status"] == "active"

    # 4. Pre-suspension token remains revoked (401), while a freshly issued session restores access (200)
    revoked_res = await client.get("/api/v1/users/me", headers=user_headers)
    assert revoked_res.status_code == 401, revoked_res.text

    await db_session.refresh(target_user)
    fresh_token = create_access_token(
        target_user.id, extra_claims={"tv": int(target_user.token_version or 0)}
    )
    restored_res = await client.get(
        "/api/v1/users/me", headers={"Authorization": f"Bearer {fresh_token}"}
    )
    assert restored_res.status_code == 200, restored_res.text


@pytest.mark.asyncio
async def test_workflow_e_admin_moderation_and_settings(
    client: AsyncClient, db_session: AsyncSession
):
    """
    Workflow E:
    1. User submits report.
    2. Admin lists all reports.
    3. Admin moderates report status.
    4. Admin reads platform settings.
    5. Admin updates platform settings and verifies persistence.
    """
    cat = await get_or_create_category(db_session)

    admin = User(
        email="admin_e@findnest.in",
        password_hash=hash_password("AdminPass123!"),
        first_name="Admin",
        last_name="Super",
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    author = User(
        email="author_e@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Author",
        last_name="User",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    db_session.add_all([admin, author])
    await db_session.commit()
    await db_session.refresh(admin)
    await db_session.refresh(author)

    admin_token = create_access_token(admin.id)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    author_token = create_access_token(author.id)
    author_headers = {"Authorization": f"Bearer {author_token}"}

    # 1. User submits report
    rep_res = await client.post(
        "/api/v1/reports/",
        json={
            "item_name": "Titan Watch Gold",
            "description": "Gold analog watch with metal strap",
            "category_id": str(cat.id),
            "type": "lost",
            "district": "Hyderabad",
            "state": "Telangana",
            "event_date": str(date.today()),
        },
        headers=author_headers,
    )
    assert rep_res.status_code == 201
    report_id = rep_res.json()["id"]

    # 2. Admin lists all reports
    admin_reps = await client.get("/api/v1/admin/reports", headers=admin_headers)
    assert admin_reps.status_code == 200
    assert len(admin_reps.json()) >= 1

    # 3. Admin moderates report status to 'cancelled'
    mod_res = await client.put(
        f"/api/v1/admin/reports/{report_id}/status",
        json={"status": "cancelled", "reason": "Report marked cancelled by admin moderation."},
        headers=admin_headers,
    )
    assert mod_res.status_code == 200, mod_res.text
    assert mod_res.json()["status"] == "cancelled"

    # 4. Admin reads platform settings
    get_sett = await client.get("/api/v1/admin/settings", headers=admin_headers)
    assert get_sett.status_code == 200
    current_settings = get_sett.json()
    assert "text_weight" in current_settings

    # 5. Admin updates platform settings
    update_sett = await client.post(
        "/api/v1/admin/settings",
        json={
            "vision_weight": 0.35,
            "text_weight": 0.35,
            "geo_weight": 0.15,
            "time_weight": 0.15,
            "alert_threshold": 0.70,
            "officer_radius_km": 15.0,
            "escrow_fee_percent": 5.0,
        },
        headers=admin_headers,
    )
    assert update_sett.status_code == 200, update_sett.text
    persisted = update_sett.json()
    assert persisted["alert_threshold"] == 0.70
    assert persisted["text_weight"] == 0.35
