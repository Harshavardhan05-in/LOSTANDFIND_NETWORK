"""
FindNest Claims, Verification & Messaging Integration Tests.
"""

from datetime import date
from decimal import Decimal
import pytest

from app.core.security import create_access_token, hash_password
from app.models.category import Category
from app.models.claim import ClaimStatus
from app.models.report import Report, ReportStatus, ReportType
from app.models.user import AccountStatus, User, UserRole


@pytest.mark.asyncio
async def test_claim_verification_and_messaging_lifecycle(client, db_session):
    """Test claim submission, officer approval, conversation unlocking, and messaging."""
    # 1. Setup Owner, Finder, Officer, and Stranger
    owner = User(
        email="owner_c@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Owner",
        last_name="User",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    finder = User(
        email="finder_c@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Finder",
        last_name="User",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    officer = User(
        email="officer_c@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Campus",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    stranger = User(
        email="stranger_c@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Unrelated",
        last_name="User",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat = Category(name="Wallets", slug="wallets", icon="Wallet")
    db_session.add_all([owner, finder, officer, stranger, cat])
    await db_session.commit()
    await db_session.refresh(owner)
    await db_session.refresh(finder)
    await db_session.refresh(officer)
    await db_session.refresh(stranger)
    await db_session.refresh(cat)

    owner_token = create_access_token(subject=str(owner.id))
    finder_token = create_access_token(subject=str(finder.id))
    officer_token = create_access_token(subject=str(officer.id))
    stranger_token = create_access_token(subject=str(stranger.id))

    # 2. Owner has a lost wallet report
    lost_rep = Report(
        user_id=owner.id,
        type=ReportType.LOST,
        status=ReportStatus.ACTIVE,
        category_id=cat.id,
        item_name="Brown Leather Tommy Hilfiger Wallet",
        description="Lost with credit card and metro card",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
        reward_amount=Decimal("500.00"),
    )
    # Finder has a found wallet report
    found_rep = Report(
        user_id=finder.id,
        type=ReportType.FOUND,
        status=ReportStatus.ACTIVE,
        category_id=cat.id,
        item_name="Leather Wallet",
        description="Found in bus shelter",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
    )
    db_session.add_all([lost_rep, found_rep])
    await db_session.commit()
    await db_session.refresh(lost_rep)
    await db_session.refresh(found_rep)

    # 3. Owner submits an ownership claim with evidence
    claim_payload = {
        "lost_report_id": str(lost_rep.id),
        "found_report_id": str(found_rep.id),
        "evidence": [
            {
                "evidence_type": "receipt",
                "description": "Original purchase invoice from Tommy Hilfiger store",
            }
        ],
        "answers": [],
    }
    res_claim = await client.post(
        "/api/v1/claims/",
        json=claim_payload,
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert res_claim.status_code == 201
    claim_data = res_claim.json()
    claim_id = claim_data["id"]
    assert claim_data["status"] == "pending"
    assert len(claim_data["evidence"]) == 1

    # 4. Security Officer reviews and APPROVES the claim
    review_payload = {
        "status": "approved",
        "officer_notes": "Invoice serial number and card bank matched verified identity.",
    }
    res_review = await client.patch(
        f"/api/v1/claims/{claim_id}/review",
        json=review_payload,
        headers={"Authorization": f"Bearer {officer_token}"},
    )
    assert res_review.status_code == 200
    assert res_review.json()["status"] == "approved"

    # 5. Check that Conversation was automatically unlocked for Owner & Finder
    res_convs = await client.get(
        "/api/v1/messages/conversations",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert res_convs.status_code == 200
    convs_data = res_convs.json()
    assert convs_data["total"] >= 1
    conv_id = convs_data["items"][0]["id"]

    # 6. Owner sends private message in the conversation
    msg_payload = {"content": "Hello! Thank you so much for finding my wallet. Can we meet at the security desk?"}
    res_msg = await client.post(
        f"/api/v1/messages/conversations/{conv_id}/messages",
        json=msg_payload,
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert res_msg.status_code == 201
    assert res_msg.json()["content"] == msg_payload["content"]

    # 7. Finder lists messages and reads it
    res_read = await client.get(
        f"/api/v1/messages/conversations/{conv_id}/messages",
        headers={"Authorization": f"Bearer {finder_token}"},
    )
    assert res_read.status_code == 200
    read_data = res_read.json()
    assert read_data["total"] == 1
    assert read_data["items"][0]["sender_id"] == str(owner.id)

    # 8. Stranger is blocked from accessing the conversation -> 403 Forbidden
    res_blocked = await client.get(
        f"/api/v1/messages/conversations/{conv_id}/messages",
        headers={"Authorization": f"Bearer {stranger_token}"},
    )
    assert res_blocked.status_code == 403
