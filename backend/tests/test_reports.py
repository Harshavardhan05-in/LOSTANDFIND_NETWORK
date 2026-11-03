"""
FindNest Lost & Found Reports Integration Tests.
"""

from datetime import date, timedelta
import pytest
from app.core.security import create_access_token, hash_password
from app.models.category import Category
from app.models.user import AccountStatus, User, UserRole


@pytest.mark.asyncio
async def test_report_lifecycle_and_privacy_boundaries(client, db_session):
    """Test report creation, private clue isolation, search, and cancellation."""
    # 1. Setup users
    owner = User(
        email="owner@example.com",
        password_hash=hash_password("Pass123!"),
        first_name="Report",
        last_name="Owner",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    stranger = User(
        email="stranger@example.com",
        password_hash=hash_password("Pass123!"),
        first_name="Public",
        last_name="Viewer",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    officer = User(
        email="officer_rep@example.com",
        password_hash=hash_password("Pass123!"),
        first_name="Station",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    category = Category(name="Electronics", slug="electronics", icon="Smartphone")

    db_session.add_all([owner, stranger, officer, category])
    await db_session.commit()
    await db_session.refresh(owner)
    await db_session.refresh(stranger)
    await db_session.refresh(officer)
    await db_session.refresh(category)

    owner_token = create_access_token(subject=str(owner.id))
    stranger_token = create_access_token(subject=str(stranger.id))
    officer_token = create_access_token(subject=str(officer.id))

    # 2. Test future date rejection
    future_payload = {
        "type": "lost",
        "category_id": str(category.id),
        "item_name": "iPhone 16 Pro",
        "description": "Black titanium model lost in metro",
        "state": "Telangana",
        "district": "Hyderabad",
        "event_date": str(date.today() + timedelta(days=2)),
        "reward_amount": 1000,
    }
    res_future = await client.post(
        "/api/v1/reports/",
        json=future_payload,
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert res_future.status_code in [400, 422]

    # 3. Create valid report with confidential private details
    report_payload = {
        "type": "lost",
        "category_id": str(category.id),
        "item_name": "MacBook Air M2",
        "brand": "Apple",
        "color": "Midnight",
        "description": "13-inch laptop in brown sleeve",
        "state": "Telangana",
        "district": "Hyderabad",
        "landmark": "Ameerpet Metro Gate 3",
        "event_date": str(date.today() - timedelta(days=1)),
        "reward_amount": 2000,
        "private_details": {
            "unique_marks": "Small dent on right hinge",
            "hidden_characteristics": "Custom sticker of Python on bottom lid",
        },
    }
    res_create = await client.post(
        "/api/v1/reports/",
        json=report_payload,
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert res_create.status_code == 201
    created_data = res_create.json()
    report_id = created_data["id"]
    assert created_data["item_name"] == "MacBook Air M2"
    assert float(created_data["reward_amount"]) == 2000.0

    # 4. Verify Privacy Boundary: Stranger fetching the report should NOT see private details
    res_stranger = await client.get(
        f"/api/v1/reports/{report_id}",
        headers={"Authorization": f"Bearer {stranger_token}"},
    )
    assert res_stranger.status_code == 200
    stranger_data = res_stranger.json()
    assert stranger_data["private_details"] is None

    # 5. Verify Owner CAN see private details
    res_owner = await client.get(
        f"/api/v1/reports/{report_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert res_owner.status_code == 200
    owner_data = res_owner.json()
    assert owner_data["private_details"] is not None
    assert owner_data["private_details"]["unique_marks"] == "Small dent on right hinge"

    # 6. Verify Security Officer CAN see private details for verification
    res_officer = await client.get(
        f"/api/v1/reports/{report_id}",
        headers={"Authorization": f"Bearer {officer_token}"},
    )
    assert res_officer.status_code == 200
    officer_data = res_officer.json()
    assert officer_data["private_details"] is not None

    # 7. Test Keyword Search
    res_search = await client.get("/api/v1/search/text?q=Ameerpet")
    assert res_search.status_code == 200
    search_data = res_search.json()
    assert search_data["total"] >= 1
    assert search_data["items"][0]["item_name"] == "MacBook Air M2"

    # 8. Test Cancellation
    res_cancel = await client.delete(
        f"/api/v1/reports/{report_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert res_cancel.status_code == 200
