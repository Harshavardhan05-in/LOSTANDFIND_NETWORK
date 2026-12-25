"""
FindNest Claim Eligibility Business Rule Tests.

Rules verified across BOTH POST /api/v1/claims/ and POST /api/v1/claims/submit-with-evidence:
- FOUND report + different user (with their own LOST report) = allowed (201).
- FOUND report + report owner = rejected (403 Forbidden).
- LOST report as claim target + report owner = rejected (403 Forbidden).
- LOST report as claim target + different user = rejected (422 Unprocessable Content).
- Swapped report types (lost_report_id=FOUND, found_report_id=LOST) = rejected (422).
- Claiming using someone else's LOST report = rejected (403 Forbidden).
"""

from __future__ import annotations

from datetime import date

import pytest

from app.core.security import create_access_token, hash_password
from app.models.category import Category
from app.models.report import Report, ReportStatus, ReportType
from app.models.user import AccountStatus, User, UserRole


async def _seed_eligibility_fixtures(db_session):
    loser = User(
        email="elig_loser@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Loser",
        last_name="User",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    finder = User(
        email="elig_finder@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Finder",
        last_name="User",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    bystander = User(
        email="elig_bystander@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Bystander",
        last_name="User",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat = Category(name="Wallets", slug="wallets-money", icon="Wallet")
    db_session.add_all([loser, finder, bystander, cat])
    await db_session.commit()
    for obj in (loser, finder, bystander, cat):
        await db_session.refresh(obj)

    lost_by_loser = Report(
        user_id=loser.id,
        category_id=cat.id,
        type=ReportType.LOST,
        item_name="Black Leather Wallet",
        description="Lost near station gate",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
        status=ReportStatus.ACTIVE,
    )
    found_by_finder = Report(
        user_id=finder.id,
        category_id=cat.id,
        type=ReportType.FOUND,
        item_name="Black Leather Wallet",
        description="Found near station gate",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
        status=ReportStatus.ACTIVE,
    )
    lost_by_finder = Report(
        user_id=finder.id,
        category_id=cat.id,
        type=ReportType.LOST,
        item_name="Silver Watch",
        description="Finder's own lost watch",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
        status=ReportStatus.ACTIVE,
    )
    found_by_loser = Report(
        user_id=loser.id,
        category_id=cat.id,
        type=ReportType.FOUND,
        item_name="Blue Umbrella",
        description="Loser's own found umbrella",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
        status=ReportStatus.ACTIVE,
    )
    db_session.add_all([lost_by_loser, found_by_finder, lost_by_finder, found_by_loser])
    await db_session.commit()
    for r in (lost_by_loser, found_by_finder, lost_by_finder, found_by_loser):
        await db_session.refresh(r)

    return loser, finder, bystander, lost_by_loser, found_by_finder, lost_by_finder, found_by_loser


def _hdr(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(subject=str(user.id))}"}


@pytest.mark.asyncio
async def test_claim_eligibility_json_and_multipart_paths(client, db_session):
    (
        loser,
        finder,
        bystander,
        lost_by_loser,
        found_by_finder,
        lost_by_finder,
        found_by_loser,
    ) = await _seed_eligibility_fixtures(db_session)

    # 1. FOUND report + report owner -> 403 on BOTH paths
    r1_json = await client.post(
        "/api/v1/claims/",
        headers=_hdr(finder),
        json={"lost_report_id": str(lost_by_finder.id), "found_report_id": str(found_by_finder.id)},
    )
    assert r1_json.status_code == 403
    assert "cannot claim a report that you created" in r1_json.text.lower()

    r1_mp = await client.post(
        "/api/v1/claims/submit-with-evidence",
        headers=_hdr(finder),
        data={"lost_report_id": str(lost_by_finder.id), "found_report_id": str(found_by_finder.id)},
    )
    assert r1_mp.status_code == 403
    assert "cannot claim a report that you created" in r1_mp.text.lower()

    # 2. LOST report as claim target + report owner -> 403 on BOTH paths
    r2_json = await client.post(
        "/api/v1/claims/",
        headers=_hdr(loser),
        json={"lost_report_id": str(lost_by_loser.id), "found_report_id": str(lost_by_loser.id)},
    )
    assert r2_json.status_code == 403

    r2_mp = await client.post(
        "/api/v1/claims/submit-with-evidence",
        headers=_hdr(loser),
        data={"lost_report_id": str(lost_by_loser.id), "found_report_id": str(lost_by_loser.id)},
    )
    assert r2_mp.status_code == 403

    # 3. LOST report as claim target + different user -> 422 on BOTH paths
    r3_json = await client.post(
        "/api/v1/claims/",
        headers=_hdr(finder),
        json={"lost_report_id": str(lost_by_finder.id), "found_report_id": str(lost_by_loser.id)},
    )
    assert r3_json.status_code == 422
    assert "only found item reports can be claimed" in r3_json.text.lower()

    r3_mp = await client.post(
        "/api/v1/claims/submit-with-evidence",
        headers=_hdr(finder),
        data={
            "lost_report_id": str(lost_by_finder.id),
            "found_report_id": str(lost_by_loser.id),
            "ownership_clues": "Trying to claim a lost report directly",
        },
    )
    assert r3_mp.status_code == 422
    assert "only found item reports can be claimed" in r3_mp.text.lower()

    # 4. Swapped report types (lost_report_id=FOUND, found_report_id=LOST) -> 422
    r4 = await client.post(
        "/api/v1/claims/",
        headers=_hdr(loser),
        json={"lost_report_id": str(found_by_loser.id), "found_report_id": str(lost_by_finder.id)},
    )
    assert r4.status_code == 422

    # 5. Different user trying to use someone else's LOST report -> 403
    r5 = await client.post(
        "/api/v1/claims/",
        headers=_hdr(bystander),
        json={"lost_report_id": str(lost_by_loser.id), "found_report_id": str(found_by_finder.id)},
    )
    assert r5.status_code == 403

    # 6. Valid: FOUND report + different user (with own LOST report) -> 201
    ok = await client.post(
        "/api/v1/claims/submit-with-evidence",
        headers=_hdr(loser),
        data={
            "lost_report_id": str(lost_by_loser.id),
            "found_report_id": str(found_by_finder.id),
            "ownership_clues": "Contains my green metro pass and monogrammed initials",
        },
    )
    assert ok.status_code == 201
    assert ok.json()["found_report_id"] == str(found_by_finder.id)
    assert ok.json()["claimant_id"] == str(loser.id)
