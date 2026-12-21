"""
FindNest Super Admin & Security Officer Integration Tests.

Tests admin dashboard metrics, user moderation, audit logging,
dispute resolution, and officer duty management.
"""

from datetime import date
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password
from app.models.category import Category
from app.models.claim import Claim, ClaimStatus
from app.models.dispute import Dispute, DisputeStatus, DisputeType
from app.models.report import Report, ReportStatus, ReportType
from app.models.user import AccountStatus, User, UserRole


@pytest.mark.asyncio
async def test_admin_metrics_and_user_moderation(
    client: AsyncClient, db_session: AsyncSession
):
    """Test super admin dashboard stats, user moderation, and audit logs."""
    # 1. Setup Admin and Normal User
    admin = User(
        email="superadmin_test@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Super",
        last_name="Admin",
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    user = User(
        email="bad_user@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Bad",
        last_name="Actor",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    db_session.add_all([admin, user])
    await db_session.commit()

    admin_token = create_access_token(admin.id)
    user_token = create_access_token(user.id)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    user_headers = {"Authorization": f"Bearer {user_token}"}

    # 2. Non-admin accessing admin routes receives 403 Forbidden
    unauth_res = await client.get("/api/v1/admin/stats", headers=user_headers)
    assert unauth_res.status_code == 403

    # 3. Super Admin gets metrics
    stats_res = await client.get("/api/v1/admin/stats", headers=admin_headers)
    assert stats_res.status_code == 200, stats_res.text
    stats = stats_res.json()
    assert stats["total_users"] >= 2
    assert "successful_recoveries" in stats

    # 4. Super Admin lists users
    users_res = await client.get("/api/v1/admin/users", headers=admin_headers)
    assert users_res.status_code == 200
    assert len(users_res.json()) >= 2

    # 5. Super Admin suspends the user
    update_res = await client.put(
        f"/api/v1/admin/users/{user.id}",
        json={
            "status": AccountStatus.SUSPENDED.value,
            "reason": "Suspicious fraudulent claims reported by campus security",
        },
        headers=admin_headers,
    )
    assert update_res.status_code == 200, update_res.text
    assert update_res.json()["status"] == AccountStatus.SUSPENDED.value

    # 6. Verify audit logs record this moderation action
    audit_res = await client.get("/api/v1/admin/audit-logs", headers=admin_headers)
    assert audit_res.status_code == 200
    logs = audit_res.json()
    assert len(logs) >= 1
    assert any(
        log["action"] == "admin_update_user" and log["resource_type"] == "user"
        for log in logs
    )


@pytest.mark.asyncio
async def test_admin_dispute_resolution(
    client: AsyncClient, db_session: AsyncSession
):
    """Test dispute resolution workflow by Super Admin."""
    admin = User(
        email="admin_disp@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Dispute",
        last_name="Admin",
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    user = User(
        email="claimant_disp@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Raiser",
        last_name="User",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    db_session.add_all([admin, user])
    await db_session.commit()

    dispute = Dispute(
        raised_by=user.id,
        type=DisputeType.CLAIM_DISPUTE,
        description="Finder is refusing to show up at designated police station",
        status=DisputeStatus.OPEN,
    )
    db_session.add(dispute)
    await db_session.commit()

    admin_token = create_access_token(admin.id)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # List disputes
    res = await client.get("/api/v1/admin/disputes", headers=admin_headers)
    assert res.status_code == 200
    assert len(res.json()) >= 1

    # Resolve dispute
    resolve_res = await client.post(
        f"/api/v1/admin/disputes/{dispute.id}/resolve",
        json={
            "resolution": "Contacted finder and verified alternative handover at campus security desk.",
            "status": "resolved",
        },
        headers=admin_headers,
    )
    assert resolve_res.status_code == 200, resolve_res.text
    disp_data = resolve_res.json()
    assert disp_data["status"] == "resolved"


@pytest.mark.asyncio
async def test_officer_dashboard_and_duty(
    client: AsyncClient, db_session: AsyncSession
):
    """Test security officer dashboard, duty toggle, and case assignment."""
    officer = User(
        email="officer_duty@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Duty",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    category = Category(
        name="Officer Electronics",
        slug="officer-electronics",
    )
    db_session.add_all([officer, category])
    await db_session.commit()

    officer_token = create_access_token(officer.id)
    officer_headers = {"Authorization": f"Bearer {officer_token}"}

    # 1. Get dashboard
    dash_res = await client.get("/api/v1/officer/dashboard", headers=officer_headers)
    assert dash_res.status_code == 200, dash_res.text
    dash = dash_res.json()
    assert "active_assigned_claims" in dash

    # 2. Update duty status
    duty_res = await client.post(
        "/api/v1/officer/duty",
        json={
            "is_available": True,
            "badge_number": "SEC-HYD-9981",
        },
        headers=officer_headers,
    )
    assert duty_res.status_code == 200, duty_res.text
    duty_data = duty_res.json()
    assert duty_data["badge_number"] == "SEC-HYD-9981"
    assert duty_data["is_available"] is True

    # 3. Setup independent citizen reports and claim to test legitimate assignment
    citizen = User(
        email="citizen_duty@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Citizen",
        last_name="Owner",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    finder_citizen = User(
        email="finder_duty@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Finder",
        last_name="Citizen",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    db_session.add_all([citizen, finder_citizen])
    await db_session.commit()
    await db_session.refresh(citizen)
    await db_session.refresh(finder_citizen)

    found_rep = Report(
        user_id=finder_citizen.id,
        category_id=category.id,
        type=ReportType.FOUND,
        item_name="Found Keys",
        description="Keys found at terminal",
        event_date=date(2026, 11, 2),
        state="Telangana",
        district="Rangareddy",
        status=ReportStatus.ACTIVE,
    )
    lost_rep = Report(
        user_id=citizen.id,
        category_id=category.id,
        type=ReportType.LOST,
        item_name="Lost Keys",
        description="Lost my car keys",
        event_date=date(2026, 11, 2),
        state="Telangana",
        district="Rangareddy",
        status=ReportStatus.ACTIVE,
    )
    # Also create a conflicted claim where the officer is the claimant/owner
    own_found_rep = Report(
        user_id=officer.id,
        category_id=category.id,
        type=ReportType.FOUND,
        item_name="Officer Own Found Item",
        description="Officer found item",
        event_date=date(2026, 11, 2),
        state="Telangana",
        district="Rangareddy",
        status=ReportStatus.ACTIVE,
    )
    db_session.add_all([found_rep, lost_rep, own_found_rep])
    await db_session.commit()

    claim = Claim(
        found_report_id=found_rep.id,
        lost_report_id=lost_rep.id,
        claimant_id=citizen.id,
        status=ClaimStatus.PENDING,
    )
    conflicted_claim = Claim(
        found_report_id=own_found_rep.id,
        lost_report_id=lost_rep.id,
        claimant_id=citizen.id,
        status=ClaimStatus.PENDING,
    )
    db_session.add_all([claim, conflicted_claim])
    await db_session.commit()

    # 3b. Conflict-of-interest assignment MUST be blocked
    self_assign_res = await client.post(
        "/api/v1/officer/assign",
        json={
            "officer_id": str(officer.id),
            "claim_id": str(conflicted_claim.id),
            "notes": "Should be blocked",
        },
        headers=officer_headers,
    )
    assert self_assign_res.status_code == 403

    # 4. Assign legitimate independent case
    assign_res = await client.post(
        "/api/v1/officer/assign",
        json={
            "officer_id": str(officer.id),
            "claim_id": str(claim.id),
            "notes": "Assigned to airport division officer",
        },
        headers=officer_headers,
    )
    assert assign_res.status_code == 201, assign_res.text
    assert assign_res.json()["status"] == "accepted"

    # 5. List assigned cases
    cases_res = await client.get("/api/v1/officer/cases", headers=officer_headers)
    assert cases_res.status_code == 200
    assert len(cases_res.json()) >= 1
