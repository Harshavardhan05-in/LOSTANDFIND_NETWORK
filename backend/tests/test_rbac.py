"""
FindNest Role-Based Access Control (RBAC) Integration Tests.
"""

import pytest
from app.core.security import create_access_token, hash_password
from app.models.user import AccountStatus, User, UserRole


@pytest.mark.asyncio
async def test_rbac_enforcement(client, db_session):
    """Verify that role restrictions are strictly enforced across user, officer, and admin."""
    # 1. Create an Individual User
    user = User(
        email="citizen@findnest.in",
        password_hash=hash_password("UserPass123!"),
        first_name="Citizen",
        last_name="User",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    # 2. Create a Security Officer
    officer = User(
        email="officer@findnest.in",
        password_hash=hash_password("OfficerPass123!"),
        first_name="Transit",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    # 3. Create a Super Admin
    admin = User(
        email="admin@findnest.in",
        password_hash=hash_password("AdminPass123!"),
        first_name="Super",
        last_name="Admin",
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    db_session.add_all([user, officer, admin])
    await db_session.commit()
    await db_session.refresh(user)
    await db_session.refresh(officer)
    await db_session.refresh(admin)

    user_token = create_access_token(subject=str(user.id))
    officer_token = create_access_token(subject=str(officer.id))
    admin_token = create_access_token(subject=str(admin.id))

    # --- Test 1: Individual user tries to access /officer/cases -> 403 Forbidden
    res = await client.get(
        "/api/v1/officer/cases",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert res.status_code == 403

    # --- Test 2: Individual user tries to access /admin/stats -> 403 Forbidden
    res = await client.get(
        "/api/v1/admin/stats",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert res.status_code == 403

    # --- Test 3: Officer tries to access /admin/stats -> 403 Forbidden
    res = await client.get(
        "/api/v1/admin/stats",
        headers={"Authorization": f"Bearer {officer_token}"},
    )
    assert res.status_code == 403

    # --- Test 4: Officer accesses /officer/cases -> 200 OK
    res = await client.get(
        "/api/v1/officer/cases",
        headers={"Authorization": f"Bearer {officer_token}"},
    )
    assert res.status_code == 200

    # --- Test 5: Super Admin accesses /admin/stats -> 200 OK
    res = await client.get(
        "/api/v1/admin/stats",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res.status_code == 200
