"""
FindNest AI Matching Engine Integration Tests.
"""

from datetime import date
from decimal import Decimal
import pytest

from app.core.security import create_access_token, hash_password
from app.models.category import Category
from app.models.match import MatchStatus
from app.models.report import Report, ReportStatus, ReportType
from app.models.user import AccountStatus, User, UserRole
from app.services.match_service import MatchService


@pytest.mark.asyncio
async def test_ai_matching_engine_bidirectional(client, db_session):
    """Verify bidirectional AI matching, evidence calculation, and idempotency."""
    # 1. Setup Users & Category
    user_a = User(
        email="loser@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Ramesh",
        last_name="Kumar",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    user_b = User(
        email="finder@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Suresh",
        last_name="Verma",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    category = Category(name="Electronics", slug="electronics", icon="Laptop")
    db_session.add_all([user_a, user_b, category])
    await db_session.commit()
    await db_session.refresh(user_a)
    await db_session.refresh(user_b)
    await db_session.refresh(category)

    # 2. User A reports LOST Dell XPS Laptop in Hyderabad
    lost_report = Report(
        user_id=user_a.id,
        type=ReportType.LOST,
        status=ReportStatus.ACTIVE,
        category_id=category.id,
        item_name="Dell XPS 15 Silver Laptop",
        brand="Dell",
        color="Silver",
        description="Left in cafeteria near entrance",
        state="Telangana",
        district="Hyderabad",
        landmark="Cyber Towers Food Court",
        event_date=date.today(),
        reward_amount=Decimal("1500.00"),
    )
    db_session.add(lost_report)
    await db_session.commit()
    await db_session.refresh(lost_report)

    # 3. User B reports FOUND Dell Laptop at Cyber Towers
    found_report = Report(
        user_id=user_b.id,
        type=ReportType.FOUND,
        status=ReportStatus.ACTIVE,
        category_id=category.id,
        item_name="Dell Laptop",
        brand="Dell",
        color="Silver",
        description="Found unattended on cafeteria table",
        state="Telangana",
        district="Hyderabad",
        landmark="Cyber Towers Food Court",
        event_date=date.today(),
    )
    db_session.add(found_report)
    await db_session.commit()
    await db_session.refresh(found_report)

    # 4. Trigger AI Matching Engine
    match_service = MatchService(db_session)
    matches = await match_service.compute_matches_for_report(found_report.id)

    assert len(matches) == 1
    ai_match = matches[0]
    assert ai_match.lost_report_id == lost_report.id
    assert ai_match.found_report_id == found_report.id
    # Confidence should be high given identical brand, color, location, and date
    assert ai_match.overall_confidence >= Decimal("0.70")
    assert ai_match.status == MatchStatus.PENDING

    # 5. Verify Idempotent Reprocessing (does not create duplicate records)
    matches_again = await match_service.compute_matches_for_report(lost_report.id)
    assert len(matches_again) == 1
    assert matches_again[0].id == ai_match.id

    # 6. Test GET /matches/ API for User A
    token_a = create_access_token(subject=str(user_a.id))
    res = await client.get(
        "/api/v1/matches/",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 1
    match_item = data["items"][0]
    assert match_item["lost_report_id"] == str(lost_report.id)
    assert len(match_item["evidence"]) >= 2

    # 7. Test Dismiss Match
    res_dismiss = await client.post(
        f"/api/v1/matches/{ai_match.id}/dismiss",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert res_dismiss.status_code == 200

    # 8. Check that dismissed match no longer appears in active matches list
    res_after = await client.get(
        "/api/v1/matches/",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert res_after.status_code == 200
    assert res_after.json()["total"] == 0
