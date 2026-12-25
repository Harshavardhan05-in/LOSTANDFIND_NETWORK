"""
Comprehensive Backend Tests for FindNest Ownership Verification Improvements:
1. Category-based verification questions & custom owner questions.
2. Claim appeal & independent second-level review workflow.
3. Immutable, chronological, role-redacted verification history timeline.
"""

from datetime import date
import pytest
from sqlalchemy import select

from app.core.security import create_access_token, hash_password
from app.models.category import Category
from app.models.claim import AppealStatus, ClaimStatus, VerificationQuestion
from app.models.notification import Notification
from app.models.user import AccountStatus, User, UserRole


def _pdf_bytes(label: str = "appeal") -> bytes:
    return (
        f"%PDF-1.4\n% {label}\n1 0 obj\n<< /Type /Catalog >>\nendobj\n"
        f"trailer\n<< /Root 1 0 R >>\n%%EOF\n"
    ).encode("utf-8")


@pytest.mark.asyncio
async def test_category_verification_questions_templates_custom_and_tamper_guards(client, db_session):
    """Category templates return relevant questions; owners add custom ones; invalid/inactive/tampered edits blocked."""
    finder = User(
        email="vq_finder@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Finder",
        last_name="One",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    claimant = User(
        email="vq_claimant@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Owner",
        last_name="One",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    stranger = User(
        email="vq_stranger@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Other",
        last_name="User",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    electronics = Category(name="Electronics", slug="electronics", icon="Smartphone")
    bags = Category(name="Bags & Luggage", slug="bags-luggage", icon="Briefcase")
    documents = Category(name="Documents & IDs", slug="documents-ids", icon="FileText")
    jewellery = Category(name="Jewellery & Watches", slug="jewellery-watches", icon="Watch")
    clothing = Category(name="Clothing & Accessories", slug="clothing-accessories", icon="Shirt")
    db_session.add_all([finder, claimant, stranger, electronics, bags, documents, jewellery, clothing])
    await db_session.commit()
    for obj in (finder, claimant, stranger, electronics, bags, documents, jewellery, clothing):
        await db_session.refresh(obj)

    h_finder = {"Authorization": f"Bearer {create_access_token(subject=str(finder.id))}"}
    h_claimant = {"Authorization": f"Bearer {create_access_token(subject=str(claimant.id))}"}
    h_stranger = {"Authorization": f"Bearer {create_access_token(subject=str(stranger.id))}"}

    # 1. Category-specific templates work for all requested categories
    for cat_slug, expected_key in (
        ("electronics", "electronics"),
        ("bags-luggage", "bags"),
        ("documents-ids", "documents"),
        ("jewellery-watches", "jewellery"),
        ("clothing-accessories", "clothing"),
    ):
        tpl_res = await client.get(f"/api/v1/categories/question-templates?category_slug={cat_slug}")
        assert tpl_res.status_code == 200
        items = tpl_res.json()
        assert len(items) >= 2
        assert all(item["category_key"] == expected_key for item in items)
        assert all("expected_answer" not in item for item in items)

    # 2. Subcategory inherits parent bucket cleanly when subcategory slug is generic
    sub_cat = Category(name="Custom Tech", slug="misc-item-sub", parent_id=electronics.id)
    db_session.add(sub_cat)
    await db_session.commit()
    await db_session.refresh(sub_cat)
    sub_tpl = await client.get(f"/api/v1/categories/question-templates?subcategory_id={sub_cat.id}")
    assert sub_tpl.status_code == 200
    assert sub_tpl.json()[0]["category_key"] == "electronics"

    # 3. Creating a Found report auto-materializes category questions & hides private clues
    found_secret = "SECRET-IMEI-LAST4-9182"
    found_res = await client.post(
        "/api/v1/reports/",
        headers=h_finder,
        json={
            "type": "found",
            "category_id": str(electronics.id),
            "item_name": "Gray Tablet",
            "description": "Found tablet near cafeteria counter",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": date.today().isoformat(),
            "private_details": {"hidden_characteristics": found_secret},
        },
    )
    assert found_res.status_code == 201
    found_id = found_res.json()["id"]

    other_found_res = await client.post(
        "/api/v1/reports/",
        headers=h_finder,
        json={
            "type": "found",
            "category_id": str(bags.id),
            "item_name": "Black Duffel Bag",
            "description": "Found black bag near gym locker",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": date.today().isoformat(),
        },
    )
    assert other_found_res.status_code == 201
    other_found_id = other_found_res.json()["id"]

    q_list = await client.get(f"/api/v1/reports/{found_id}/verification-questions")
    assert q_list.status_code == 200
    questions = q_list.json()
    assert len(questions) >= 2
    assert found_secret not in q_list.text

    other_q_list = await client.get(f"/api/v1/reports/{other_found_id}/verification-questions")
    other_q_id = other_q_list.json()[0]["id"]

    # 4. Unauthorized user cannot add or edit custom questions
    assert (
        await client.post(
            f"/api/v1/reports/{found_id}/verification-questions",
            headers=h_stranger,
            json={"question_text": "Sneaky unauthorized question?"},
        )
    ).status_code == 403

    # 5. Owner adds a custom question and deactivates one unused default question
    custom_q_res = await client.post(
        f"/api/v1/reports/{found_id}/verification-questions",
        headers=h_finder,
        json={"question_text": "What sticker is on the back case?"},
    )
    assert custom_q_res.status_code == 201
    custom_q_id = custom_q_res.json()["id"]

    inactive_target_id = questions[0]["id"]
    deact_res = await client.patch(
        f"/api/v1/reports/{found_id}/verification-questions/{inactive_target_id}",
        headers=h_finder,
        json={"is_active": False},
    )
    assert deact_res.status_code == 200
    assert deact_res.json()["is_active"] is False

    # Unauthorized edit blocked
    assert (
        await client.patch(
            f"/api/v1/reports/{found_id}/verification-questions/{custom_q_id}",
            headers=h_stranger,
            json={"question_text": "Tampered question wording?"},
        )
    ).status_code == 403

    # Public fetch omits inactive question
    active_after = (await client.get(f"/api/v1/reports/{found_id}/verification-questions")).json()
    assert all(q["id"] != inactive_target_id for q in active_after)
    assert any(q["id"] == custom_q_id for q in active_after)

    # 6. Claimant Lost report
    lost_res = await client.post(
        "/api/v1/reports/",
        headers=h_claimant,
        json={
            "type": "lost",
            "category_id": str(electronics.id),
            "item_name": "My Gray Tablet",
            "description": "Lost gray tablet at cafeteria",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": date.today().isoformat(),
        },
    )
    assert lost_res.status_code == 201
    lost_id = lost_res.json()["id"]

    # Unrelated question ID rejected
    bad_other = await client.post(
        "/api/v1/claims/",
        headers=h_claimant,
        json={
            "lost_report_id": lost_id,
            "found_report_id": found_id,
            "answers": [{"question_id": other_q_id, "answer_text": "Wrong report question"}],
        },
    )
    assert bad_other.status_code == 422

    # Inactive question ID rejected
    bad_inactive = await client.post(
        "/api/v1/claims/",
        headers=h_claimant,
        json={
            "lost_report_id": lost_id,
            "found_report_id": found_id,
            "answers": [{"question_id": inactive_target_id, "answer_text": "Inactive question"}],
        },
    )
    assert bad_inactive.status_code == 422

    # Valid active custom question accepted
    ok_claim = await client.post(
        "/api/v1/claims/",
        headers=h_claimant,
        json={
            "lost_report_id": lost_id,
            "found_report_id": found_id,
            "answers": [{"question_id": custom_q_id, "answer_text": "Blue crescent moon sticker"}],
        },
    )
    assert ok_claim.status_code == 201
    assert ok_claim.json()["answers"][0]["question_text"] == "What sticker is on the back case?"

    # Tampering guard: cannot edit question wording OR deactivate answered question once claim exists
    assert (
        await client.patch(
            f"/api/v1/reports/{found_id}/verification-questions/{custom_q_id}",
            headers=h_finder,
            json={"question_text": "Changed wording after claim?"},
        )
    ).status_code == 422
    assert (
        await client.patch(
            f"/api/v1/reports/{found_id}/verification-questions/{custom_q_id}",
            headers=h_finder,
            json={"is_active": False},
        )
    ).status_code == 422


@pytest.mark.asyncio
async def test_claim_appeal_second_level_review_and_history_timeline(client, db_session):
    """Full appeal lifecycle: rejection -> appeal w/ evidence -> independent reviewer -> overturn/uphold + redacted history."""
    finder = User(
        email="ap_finder@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Finder",
        last_name="App",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    claimant = User(
        email="ap_claimant@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Claimant",
        last_name="App",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    claimant_2 = User(
        email="ap_claimant2@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="ClaimantTwo",
        last_name="App",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    stranger = User(
        email="ap_stranger@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Stranger",
        last_name="App",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    officer_1 = User(
        email="ap_off1@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="First",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    officer_2 = User(
        email="ap_off2@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Second",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    officer_3 = User(
        email="ap_off3@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Third",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    admin = User(
        email="ap_admin@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Admin",
        last_name="App",
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat = Category(name="Watches", slug="jewellery-watches-ap", icon="Watch")
    db_session.add_all([finder, claimant, claimant_2, stranger, officer_1, officer_2, officer_3, admin, cat])
    await db_session.commit()
    for obj in (finder, claimant, claimant_2, stranger, officer_1, officer_2, officer_3, admin, cat):
        await db_session.refresh(obj)

    h_finder = {"Authorization": f"Bearer {create_access_token(subject=str(finder.id))}"}
    h_c1 = {"Authorization": f"Bearer {create_access_token(subject=str(claimant.id))}"}
    h_c2 = {"Authorization": f"Bearer {create_access_token(subject=str(claimant_2.id))}"}
    h_stranger = {"Authorization": f"Bearer {create_access_token(subject=str(stranger.id))}"}
    h_off1 = {"Authorization": f"Bearer {create_access_token(subject=str(officer_1.id))}"}
    h_off2 = {"Authorization": f"Bearer {create_access_token(subject=str(officer_2.id))}"}
    h_off3 = {"Authorization": f"Bearer {create_access_token(subject=str(officer_3.id))}"}
    h_admin = {"Authorization": f"Bearer {create_access_token(subject=str(admin.id))}"}

    finder_secret = "FOUND-WATCH-ENGRAVING-SECRET-654"
    answer_secret = "CLAIMANT-ANSWER-ENGRAVING-SECRET-654"
    internal_admin_note = "INTERNAL-ONLY-ADMIN-NOTE-DO-NOT-LEAK"
    internal_decision_note = "INTERNAL-ONLY-APPEAL-DECISION-NOTE"

    found_res = await client.post(
        "/api/v1/reports/",
        headers=h_finder,
        json={
            "type": "found",
            "category_id": str(cat.id),
            "item_name": "Silver Analog Watch",
            "description": "Found silver watch near library bench",
            "state": "Telangana",
            "district": "Hyderabad",
            "reporter_phone": "+919876501234",
            "event_date": date.today().isoformat(),
            "private_details": {"unique_marks": finder_secret},
        },
    )
    found_id = found_res.json()["id"]
    found_q_id = (await client.get(f"/api/v1/reports/{found_id}/verification-questions")).json()[0]["id"]

    lost1_id = (
        await client.post(
            "/api/v1/reports/",
            headers=h_c1,
            json={
                "type": "lost",
                "category_id": str(cat.id),
                "item_name": "My Silver Watch",
                "description": "Lost near library",
                "state": "Telangana",
                "district": "Hyderabad",
                "event_date": date.today().isoformat(),
            },
        )
    ).json()["id"]
    lost2_id = (
        await client.post(
            "/api/v1/reports/",
            headers=h_c2,
            json={
                "type": "lost",
                "category_id": str(cat.id),
                "item_name": "Lost Watch Two",
                "description": "Missing watch near lawn",
                "state": "Telangana",
                "district": "Hyderabad",
                "event_date": date.today().isoformat(),
            },
        )
    ).json()["id"]

    import json as _json

    claim1_res = await client.post(
        "/api/v1/claims/submit-with-evidence",
        headers=h_c1,
        data={
            "lost_report_id": lost1_id,
            "found_report_id": found_id,
            "ownership_clues": "Silver watch with family initials",
            "answers_json": _json.dumps([{"question_id": found_q_id, "answer_text": answer_secret}]),
        },
        files=[("files", ("receipt1.pdf", _pdf_bytes("initial"), "application/pdf"))],
    )
    assert claim1_res.status_code == 201
    claim1_id = claim1_res.json()["id"]

    claim2_res = await client.post(
        "/api/v1/claims/submit-with-evidence",
        headers=h_c2,
        data={
            "lost_report_id": lost2_id,
            "found_report_id": found_id,
            "ownership_clues": "Generic silver watch",
        },
    )
    assert claim2_res.status_code == 201
    claim2_id = claim2_res.json()["id"]

    # Assign both claims to Officer 1
    assert (
        await client.post(
            "/api/v1/officer/assign",
            headers=h_admin,
            json={"officer_id": str(officer_1.id), "claim_id": claim1_id},
        )
    ).status_code == 201
    assert (
        await client.post(
            "/api/v1/officer/assign",
            headers=h_admin,
            json={"officer_id": str(officer_1.id), "claim_id": claim2_id},
        )
    ).status_code == 201

    # Cannot reject without a reason
    no_reason = await client.patch(
        f"/api/v1/claims/{claim1_id}/review",
        headers=h_off1,
        json={"status": "rejected"},
    )
    assert no_reason.status_code == 422

    # Cannot appeal a non-rejected claim
    assert (
        await client.post(
            f"/api/v1/claims/{claim1_id}/appeal",
            headers=h_c1,
            data={"appeal_reason": "Trying to appeal before rejection"},
        )
    ).status_code == 422

    # Officer 1 rejects both claims with reasons (and Admin sets internal admin_note via separate admin review? check claim1)
    rej1 = await client.patch(
        f"/api/v1/claims/{claim1_id}/review",
        headers=h_off1,
        json={
            "status": "rejected",
            "rejection_reason": "Initial photo was blurry and unreadable",
        },
    )
    assert rej1.status_code == 200
    assert rej1.json()["status"] == ClaimStatus.REJECTED.value

    rej2 = await client.patch(
        f"/api/v1/claims/{claim2_id}/review",
        headers=h_off1,
        json={
            "status": "rejected",
            "rejection_reason": "No identifying engraving provided",
        },
    )
    assert rej2.status_code == 200

    # Add an internal admin_note directly on claim1 to verify it never leaks to claimant/finder
    from app.models.claim import Claim as ClaimModel

    c1_db = (await db_session.execute(select(ClaimModel).where(ClaimModel.id == __import__("uuid").UUID(claim1_id)))).scalar_one()
    c1_db.admin_notes = internal_admin_note
    await db_session.commit()

    # Non-claimant and finder cannot appeal Claim 1
    assert (
        await client.post(
            f"/api/v1/claims/{claim1_id}/appeal",
            headers=h_finder,
            data={"appeal_reason": "Finder attempting invalid appeal"},
        )
    ).status_code == 403
    assert (
        await client.post(
            f"/api/v1/claims/{claim1_id}/appeal",
            headers=h_stranger,
            data={"appeal_reason": "Stranger attempting invalid appeal"},
        )
    ).status_code == 403

    # Claimant 1 can appeal with additional evidence (previous evidence & answers preserved!)
    ap1_res = await client.post(
        f"/api/v1/claims/{claim1_id}/appeal",
        headers=h_c1,
        data={"appeal_reason": "Uploading high-resolution purchase warranty card showing exact engraving."},
        files=[("files", ("warranty.pdf", _pdf_bytes("warranty"), "application/pdf"))],
    )
    assert ap1_res.status_code == 201, ap1_res.text
    ap1 = ap1_res.json()
    ap1_id = ap1["id"]
    assert ap1["original_rejection_reason"] == "Initial photo was blurry and unreadable"
    assert ap1["assigned_reviewer_id"] is None  # redacted for claimant

    # Duplicate appeal rejected
    dup_ap = await client.post(
        f"/api/v1/claims/{claim1_id}/appeal",
        headers=h_c1,
        data={"appeal_reason": "Submitting duplicate appeal while one is active."},
    )
    assert dup_ap.status_code == 422

    # Claim is now APPEALED — handover & reporter contact MUST remain blocked!
    assert (
        await client.post(
            "/api/v1/handover/schedule",
            headers=h_c1,
            json={"claim_id": claim1_id, "method": "officer_coordinated"},
        )
    ).status_code == 400
    assert (await client.get(f"/api/v1/claims/{claim1_id}/reporter-contact", headers=h_c1)).status_code == 403

    # Cannot use first-level review endpoint on appealed claim (403 for unassigned officer, 422 for admin)
    assert (
        await client.patch(
            f"/api/v1/claims/{claim1_id}/review",
            headers=h_off2,
            json={"status": "approved", "officer_notes": "Bypass attempt"},
        )
    ).status_code == 403
    assert (
        await client.patch(
            f"/api/v1/claims/{claim1_id}/review",
            headers=h_admin,
            json={"status": "approved", "officer_notes": "Admin must use appeal endpoint"},
        )
    ).status_code == 422

    # Check admin view confirms auto-assigned reviewer is NOT original Officer 1
    admin_appeals = (await client.get(f"/api/v1/claims/{claim1_id}/appeals", headers=h_admin)).json()
    assert admin_appeals[0]["assigned_reviewer_id"] != str(officer_1.id)
    assert admin_appeals[0]["original_reviewer_id"] == str(officer_1.id)

    # Original reviewer (Officer 1) BLOCKED from reassigning or deciding their own rejection
    assert (
        await client.post(
            f"/api/v1/claims/{claim1_id}/appeals/{ap1_id}/reassign",
            headers=h_off1,
            json={"reviewer_id": str(officer_2.id)},
        )
    ).status_code == 403
    assert (
        await client.post(
            f"/api/v1/claims/{claim1_id}/appeals/{ap1_id}/review",
            headers=h_off1,
            json={"decision": "upheld", "decision_reason": "Re-confirming my own decision"},
        )
    ).status_code == 403

    # Super Admin reassigns appeal explicitly to Officer 3
    reassign_res = await client.post(
        f"/api/v1/claims/{claim1_id}/appeals/{ap1_id}/reassign",
        headers=h_admin,
        json={"reviewer_id": str(officer_3.id), "notes": "Assigned to senior desk officer"},
    )
    assert reassign_res.status_code == 200
    assert reassign_res.json()["assigned_reviewer_id"] == str(officer_3.id)

    # Officer 2 (no longer assigned) is blocked from deciding Claim 1's appeal
    assert (
        await client.post(
            f"/api/v1/claims/{claim1_id}/appeals/{ap1_id}/review",
            headers=h_off2,
            json={"decision": "overturned", "decision_reason": "Unauthorized reviewer attempt"},
        )
    ).status_code == 403

    # Short/missing decision reason rejected
    assert (
        await client.post(
            f"/api/v1/claims/{claim1_id}/appeals/{ap1_id}/review",
            headers=h_off3,
            json={"decision": "overturned", "decision_reason": "ok"},
        )
    ).status_code == 422

    # Officer 3 sees BOTH original evidence AND new appeal evidence, answers, AND found private details
    off3_view = await client.get(f"/api/v1/claims/{claim1_id}", headers=h_off3)
    assert off3_view.status_code == 200
    assert len(off3_view.json()["evidence"]) == 2
    assert len(off3_view.json()["answers"]) == 1
    assert off3_view.json()["found_report"]["private_details"]["unique_marks"] == finder_secret

    # Officer 3 OVERTURNS rejection -> claim APPROVED, handover unlocked!
    overturn_res = await client.post(
        f"/api/v1/claims/{claim1_id}/appeals/{ap1_id}/review",
        headers=h_off3,
        json={
            "decision": "overturned",
            "decision_reason": "High-res warranty card matches the watch engraving exactly.",
            "decision_notes": internal_decision_note,
        },
    )
    assert overturn_res.status_code == 200, overturn_res.text
    assert overturn_res.json()["status"] == ClaimStatus.APPROVED.value

    # Original rejection snapshot is preserved forever on the appeal record
    ap_after = (await client.get(f"/api/v1/claims/{claim1_id}/appeals", headers=h_c1)).json()[0]
    assert ap_after["status"] == AppealStatus.OVERTURNED.value
    assert ap_after["original_rejection_reason"] == "Initial photo was blurry and unreadable"
    assert ap_after["decision_reason"] == "High-res warranty card matches the watch engraving exactly."
    assert ap_after["decision_notes"] is None  # internal note redacted!

    # Internal admin_notes NEVER leaked to claimant or finder
    c1_view = await client.get(f"/api/v1/claims/{claim1_id}", headers=h_c1)
    assert c1_view.status_code == 200
    assert internal_admin_note not in c1_view.text
    assert internal_decision_note not in c1_view.text
    assert finder_secret not in c1_view.text

    # Reporter contact & handover now work for approved claimant
    rc = await client.get(f"/api/v1/claims/{claim1_id}/reporter-contact", headers=h_c1)
    assert rc.status_code == 200
    assert rc.json()["reporter_phone"] == "+919876501234"
    sched = await client.post(
        "/api/v1/handover/schedule",
        headers=h_c1,
        json={"claim_id": claim1_id, "method": "officer_coordinated", "location_description": "Desk A"},
    )
    assert sched.status_code == 201

    # Claimant 2 appeals Claim 2 -> Officer 2 UPHOLDS rejection -> cannot appeal again!
    ap2_res = await client.post(
        f"/api/v1/claims/{claim2_id}/appeal",
        headers=h_c2,
        data={"appeal_reason": "Requesting second review of my silver watch claim."},
    )
    assert ap2_res.status_code == 201
    ap2_id = ap2_res.json()["id"]
    await client.post(
        f"/api/v1/claims/{claim2_id}/appeals/{ap2_id}/reassign",
        headers=h_admin,
        json={"reviewer_id": str(officer_2.id)},
    )
    uphold_res = await client.post(
        f"/api/v1/claims/{claim2_id}/appeals/{ap2_id}/review",
        headers=h_off2,
        json={
            "decision": "upheld",
            "decision_reason": "Still lacks proof of unique engraving or purchase invoice.",
        },
    )
    assert uphold_res.status_code == 200
    assert uphold_res.json()["status"] == ClaimStatus.REJECTED.value
    # Repeated appeal after upheld decision blocked
    assert (
        await client.post(
            f"/api/v1/claims/{claim2_id}/appeal",
            headers=h_c2,
            data={"appeal_reason": "Attempting a second appeal after rejection was upheld."},
        )
    ).status_code == 422

    # Notifications created for claimant (received + decided)
    notifs = (
        await db_session.execute(select(Notification).where(Notification.user_id == claimant.id))
    ).scalars().all()
    titles = {n.title for n in notifs}
    assert "Claim Appeal Received" in titles
    assert "Appeal Approved — Claim Overturned" in titles

    # Verification History Timeline: IDOR blocked, chronological, paginated, strictly redacted
    assert (await client.get(f"/api/v1/claims/{claim1_id}/history", headers=h_stranger)).status_code == 403
    assert (await client.get(f"/api/v1/claims/{claim1_id}/history", headers=h_off2)).status_code == 403

    hist_admin = await client.get(f"/api/v1/claims/{claim1_id}/history?page=1&page_size=50", headers=h_admin)
    assert hist_admin.status_code == 200
    admin_actions = [item["action"] for item in hist_admin.json()["items"]]
    for expected_action in (
        "claim_submitted",
        "claim_evidence_uploaded",
        "claim_verification_answers_submitted",
        "claim_officer_assigned",
        "claim_rejected",
        "claim_appeal_submitted",
        "claim_appeal_reassigned",
        "claim_appeal_overturned",
        "claim_handover_unlocked",
    ):
        assert expected_action in admin_actions
    # Verify chronological ordering
    timestamps = [item["created_at"] for item in hist_admin.json()["items"]]
    assert timestamps == sorted(timestamps)
    # Secrets NEVER leak into history entries
    assert finder_secret not in hist_admin.text
    assert answer_secret not in hist_admin.text
    assert internal_decision_note not in hist_admin.text

    # Pagination works
    hist_page1 = await client.get(f"/api/v1/claims/{claim1_id}/history?page=1&page_size=3", headers=h_admin)
    assert hist_page1.status_code == 200
    assert len(hist_page1.json()["items"]) == 3
    assert hist_page1.json()["has_next"] is True

    # Claimant history hides internal reviewer IDs and admin notes
    hist_claimant = await client.get(f"/api/v1/claims/{claim1_id}/history", headers=h_c1)
    assert hist_claimant.status_code == 200
    assert all(entry["actor_id"] is None for entry in hist_claimant.json()["items"])
    assert internal_admin_note not in hist_claimant.text
    assert internal_decision_note not in hist_claimant.text

    # Finder history exposes ONLY status milestones (no private reasons, no answer counts, no evidence counts)
    hist_finder = await client.get(f"/api/v1/claims/{claim1_id}/history", headers=h_finder)
    assert hist_finder.status_code == 200
    finder_entries = hist_finder.json()["items"]
    assert len(finder_entries) > 0
    assert all(entry["reason"] is None for entry in finder_entries)
    assert all(entry["metadata"] is None for entry in finder_entries)
    assert all(entry["actor_id"] is None for entry in finder_entries)
    assert answer_secret not in hist_finder.text
    assert "Initial photo was blurry" not in hist_finder.text


@pytest.mark.asyncio
async def test_category_bucket_resolution_no_substring_collisions():
    """Word-boundary & explicit mapping must prevent accidental substring collisions."""
    from app.services.verification_question_service import resolve_template_bucket

    assert resolve_template_bucket("video-games", "Video Games") == "default"
    assert resolve_template_bucket("kids-toys", "Kids Toys") == "default"
    assert resolve_template_bucket("keyboard", "Mechanical Keyboard") == "electronics"
    assert resolve_template_bucket("solid-gold-coins", "Solid Gold Coins") == "jewellery"
    assert resolve_template_bucket("bridal-wear", "Bridal Wear") == "clothing"
    assert resolve_template_bucket("unmapped-mystery", "Mystery Item") == "default"
    assert resolve_template_bucket("id-cards", "ID Cards") == "documents"
    assert resolve_template_bucket("house-keys", "House Keys") == "keys"


@pytest.mark.asyncio
async def test_question_guards_cancelled_closed_duplicates_claim_lock_and_limit(client, db_session):
    """Covers duplicate answer IDs, cancelled/closed/expired lazy skip, idempotent defaults, claim lock, and 10-question limit."""
    from sqlalchemy import func
    from app.models.report import Report, ReportStatus, ReportType
    from app.services.verification_question_service import VerificationQuestionService

    finder = User(
        email="qg_finder@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Finder",
        last_name="QG",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    claimant = User(
        email="qg_claimant@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Claimant",
        last_name="QG",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat = Category(name="Electronics", slug="electronics-qg", icon="Smartphone")
    db_session.add_all([finder, claimant, cat])
    await db_session.commit()
    for obj in (finder, claimant, cat):
        await db_session.refresh(obj)

    h_finder = {"Authorization": f"Bearer {create_access_token(subject=str(finder.id))}"}
    h_claimant = {"Authorization": f"Bearer {create_access_token(subject=str(claimant.id))}"}

    # Cancelled / closed / expired reports must NOT lazily materialize questions
    for st in (ReportStatus.CANCELLED, ReportStatus.CLOSED, ReportStatus.EXPIRED):
        rep = Report(
            user_id=finder.id,
            type=ReportType.FOUND,
            category_id=cat.id,
            item_name=f"Inactive {st.value} Phone",
            description="Found phone",
            state="Telangana",
            district="Hyderabad",
            event_date=date.today(),
            status=st,
        )
        db_session.add(rep)
        await db_session.commit()
        await db_session.refresh(rep)

        res = await client.get(f"/api/v1/reports/{rep.id}/verification-questions")
        assert res.status_code == 200
        assert res.json() == []
        cnt = await db_session.scalar(
            select(func.count(VerificationQuestion.id)).where(VerificationQuestion.report_id == rep.id)
        )
        assert cnt == 0

    # Active report: calling ensure_default_questions_for_report twice creates no duplicates
    active_found = Report(
        user_id=finder.id,
        type=ReportType.FOUND,
        category_id=cat.id,
        item_name="Active QG Laptop",
        description="Found laptop",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
        status=ReportStatus.ACTIVE,
    )
    db_session.add(active_found)
    await db_session.commit()
    await db_session.refresh(active_found)

    svc = VerificationQuestionService(db_session)
    q1 = await svc.ensure_default_questions_for_report(active_found)
    await db_session.commit()
    q2 = await svc.ensure_default_questions_for_report(active_found)
    assert len(q1) == len(q2)
    assert {q.id for q in q1} == {q.id for q in q2}

    # Enforce 10 active question limit
    current_count = len(q1)
    for i in range(10 - current_count):
        add_res = await client.post(
            f"/api/v1/reports/{active_found.id}/verification-questions",
            headers=h_finder,
            json={"question_text": f"Extra custom check question number {i + 1}?"},
        )
        assert add_res.status_code == 201, add_res.text

    over_limit = await client.post(
        f"/api/v1/reports/{active_found.id}/verification-questions",
        headers=h_finder,
        json={"question_text": "Eleventh question should fail limit check?"},
    )
    assert over_limit.status_code == 422

    # Separate report for duplicate question IDs + claim lock tests
    lock_found_res = await client.post(
        "/api/v1/reports/",
        headers=h_finder,
        json={
            "type": "found",
            "category_id": str(cat.id),
            "item_name": "Lock Test Tablet",
            "description": "Found tablet",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": date.today().isoformat(),
        },
    )
    assert lock_found_res.status_code == 201
    lock_found_id = lock_found_res.json()["id"]
    first_q_id = (await client.get(f"/api/v1/reports/{lock_found_id}/verification-questions")).json()[0]["id"]

    lost_id = (
        await client.post(
            "/api/v1/reports/",
            headers=h_claimant,
            json={
                "type": "lost",
                "category_id": str(cat.id),
                "item_name": "My Lock Test Tablet",
                "description": "Lost tablet",
                "state": "Telangana",
                "district": "Hyderabad",
                "event_date": date.today().isoformat(),
            },
        )
    ).json()["id"]

    # Duplicate question_id in one submission rejected (422)
    dup_q = await client.post(
        "/api/v1/claims/",
        headers=h_claimant,
        json={
            "lost_report_id": lost_id,
            "found_report_id": lock_found_id,
            "answers": [
                {"question_id": first_q_id, "answer_text": "First answer"},
                {"question_id": first_q_id, "answer_text": "Duplicate question answer"},
            ],
        },
    )
    assert dup_q.status_code == 422

    # Submit valid claim -> adding custom questions afterward is blocked (422)
    ok_claim = await client.post(
        "/api/v1/claims/",
        headers=h_claimant,
        json={
            "lost_report_id": lost_id,
            "found_report_id": lock_found_id,
            "answers": [{"question_id": first_q_id, "answer_text": "Valid answer"}],
        },
    )
    assert ok_claim.status_code == 201

    after_claim_add = await client.post(
        f"/api/v1/reports/{lock_found_id}/verification-questions",
        headers=h_finder,
        json={"question_text": "Late question added after claim exists?"},
    )
    assert after_claim_add.status_code == 422


@pytest.mark.asyncio
async def test_appeal_audit_fixes_assignment_recusal_eligibility_match_and_cleanup(client, db_session, tmp_path):
    """Covers APPEALED officer assign block, report & contact recusal, inactive/suspended reviewers,
    overturn report-status & conflict guards, AIMatch restoration, notification resilience, upload cleanup,
    and handover events in claim history."""
    import uuid as _uuid
    from pathlib import Path
    from unittest.mock import patch
    from app.models.match import AIMatch, MatchStatus
    from app.models.report import Report, ReportStatus
    from app.models.user import SecurityOfficerProfile
    from app.services.claim_service import ClaimService
    from app.services.storage_service import StorageService

    finder = User(
        email="af_finder@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Finder",
        last_name="AF",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    claimant = User(
        email="af_claimant@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Claimant",
        last_name="AF",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    claimant_2 = User(
        email="af_claimant2@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="ClaimantTwo",
        last_name="AF",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    off1 = User(
        email="af_off1@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Off",
        last_name="One",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    off_suspended = User(
        email="af_off_susp@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Off",
        last_name="Susp",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.SUSPENDED,
        email_verified=True,
    )
    off_unavail = User(
        email="af_off_unavail@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Off",
        last_name="Unavail",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    off2_avail = User(
        email="af_off2@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Off",
        last_name="Two",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    off3 = User(
        email="af_off3@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Off",
        last_name="Three",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    admin = User(
        email="af_admin@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Admin",
        last_name="AF",
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat = Category(name="Bags", slug="bags-af", icon="Briefcase")
    db_session.add_all([finder, claimant, claimant_2, off1, off_suspended, off_unavail, off2_avail, off3, admin, cat])
    await db_session.commit()
    for obj in (finder, claimant, claimant_2, off1, off_suspended, off_unavail, off2_avail, off3, admin, cat):
        await db_session.refresh(obj)

    db_session.add_all([
        SecurityOfficerProfile(user_id=off_unavail.id, badge_number="AF-U1", is_available=False),
        SecurityOfficerProfile(user_id=off2_avail.id, badge_number="AF-A2", is_available=True),
    ])
    await db_session.commit()

    off1_id = off1.id
    off_suspended_id = off_suspended.id
    off2_avail_id = off2_avail.id
    off3_id = off3.id

    h_finder = {"Authorization": f"Bearer {create_access_token(subject=str(finder.id))}"}
    h_c1 = {"Authorization": f"Bearer {create_access_token(subject=str(claimant.id))}"}
    h_c2 = {"Authorization": f"Bearer {create_access_token(subject=str(claimant_2.id))}"}
    h_off1 = {"Authorization": f"Bearer {create_access_token(subject=str(off1_id))}"}
    h_off2 = {"Authorization": f"Bearer {create_access_token(subject=str(off2_avail_id))}"}
    h_off3 = {"Authorization": f"Bearer {create_access_token(subject=str(off3_id))}"}
    h_admin = {"Authorization": f"Bearer {create_access_token(subject=str(admin.id))}"}

    secret_clue = "AF-HIDDEN-SERIAL-9988"
    found_id = (
        await client.post(
            "/api/v1/reports/",
            headers=h_finder,
            json={
                "type": "found",
                "category_id": str(cat.id),
                "item_name": "Navy Backpack",
                "description": "Found navy backpack",
                "state": "Telangana",
                "district": "Hyderabad",
                "reporter_phone": "+919876540001",
                "event_date": date.today().isoformat(),
                "private_details": {"unique_marks": secret_clue},
            },
        )
    ).json()["id"]
    lost1_id = (
        await client.post(
            "/api/v1/reports/",
            headers=h_c1,
            json={
                "type": "lost",
                "category_id": str(cat.id),
                "item_name": "My Navy Backpack",
                "description": "Lost navy backpack",
                "state": "Telangana",
                "district": "Hyderabad",
                "event_date": date.today().isoformat(),
            },
        )
    ).json()["id"]
    lost2_id = (
        await client.post(
            "/api/v1/reports/",
            headers=h_c2,
            json={
                "type": "lost",
                "category_id": str(cat.id),
                "item_name": "Another Navy Backpack",
                "description": "Lost backpack",
                "state": "Telangana",
                "district": "Hyderabad",
                "event_date": date.today().isoformat(),
            },
        )
    ).json()["id"]

    # Reuse auto-created AIMatch (if matcher created one on report submit) or create one linked to claim 1
    from decimal import Decimal

    match_res = await db_session.execute(
        select(AIMatch).where(
            AIMatch.lost_report_id == _uuid.UUID(lost1_id),
            AIMatch.found_report_id == _uuid.UUID(found_id),
        )
    )
    match_obj = match_res.scalar_one_or_none()
    if match_obj is None:
        match_obj = AIMatch(
            lost_report_id=_uuid.UUID(lost1_id),
            found_report_id=_uuid.UUID(found_id),
            overall_confidence=Decimal("0.9200"),
            status=MatchStatus.CLAIMED,
        )
        db_session.add(match_obj)
    else:
        match_obj.status = MatchStatus.CLAIMED
    await db_session.commit()
    await db_session.refresh(match_obj)

    claim1_id = (
        await client.post(
            "/api/v1/claims/",
            headers=h_c1,
            json={
                "lost_report_id": lost1_id,
                "found_report_id": found_id,
                "match_id": str(match_obj.id),
                "ownership_clues": "Hidden serial tag inside front pocket",
            },
        )
    ).json()["id"]
    claim2_id = (
        await client.post(
            "/api/v1/claims/",
            headers=h_c2,
            json={
                "lost_report_id": lost2_id,
                "found_report_id": found_id,
                "ownership_clues": "Claims same backpack",
            },
        )
    ).json()["id"]

    # Assign claim 1 to Officer 1 and reject it -> AIMatch resets to PENDING
    assert (
        await client.post(
            "/api/v1/officer/assign",
            headers=h_admin,
            json={"officer_id": str(off1_id), "claim_id": claim1_id},
        )
    ).status_code == 201
    assert (
        await client.patch(
            f"/api/v1/claims/{claim1_id}/review",
            headers=h_off1,
            json={"status": "rejected", "rejection_reason": "Needs stronger serial proof"},
        )
    ).status_code == 200
    await db_session.refresh(match_obj)
    assert match_obj.status == MatchStatus.PENDING

    # Multi-file appeal upload cleanup: fail on 2nd file and verify 1st file is deleted from disk
    saved_paths: list[str] = []
    real_save = StorageService.save_private_evidence

    def _fail_second(file_bytes, filename, c_id, ev_id):
        if len(saved_paths) == 1:
            raise RuntimeError("Simulated storage outage on second file")
        stored = real_save(file_bytes, filename, c_id, ev_id)
        saved_paths.append(stored["file_path"])
        return stored

    with patch.object(StorageService, "save_private_evidence", side_effect=_fail_second):
        with pytest.raises(RuntimeError, match="Simulated storage outage on second file"):
            await client.post(
                f"/api/v1/claims/{claim1_id}/appeal",
                headers=h_c1,
                data={"appeal_reason": "Submitting two appeal documents to prove ownership."},
                files=[
                    ("files", ("doc1.pdf", _pdf_bytes("doc1"), "application/pdf")),
                    ("files", ("doc2.pdf", _pdf_bytes("doc2"), "application/pdf")),
                ],
            )
    assert len(saved_paths) == 1
    first_full_path = Path(StorageService.get_private_evidence_base_dir()) / saved_paths[0]
    assert not first_full_path.exists()
    # Ensure claim stays REJECTED after failed upload
    assert (await client.get(f"/api/v1/claims/{claim1_id}", headers=h_c1)).json()["status"] == ClaimStatus.REJECTED.value

    # Submit appeal successfully while mocking notification failure -> must still return 201 (not 500!)
    # Also verifies _find_independent_reviewer skips SUSPENDED & prefers available officer (off2_avail)
    with patch("app.services.notification_service.NotificationService.create_notification", side_effect=RuntimeError("SMTP down")):
        ap_res = await client.post(
            f"/api/v1/claims/{claim1_id}/appeal",
            headers=h_c1,
            data={"appeal_reason": "Attaching verified invoice proving backpack ownership."},
        )
    assert ap_res.status_code == 201, ap_res.text
    appeal_id = ap_res.json()["id"]

    admin_appeals = (await client.get(f"/api/v1/claims/{claim1_id}/appeals", headers=h_admin)).json()
    assert admin_appeals[0]["assigned_reviewer_id"] == str(off2_avail_id)

    # Normal officer assignment endpoint MUST reject APPEALED claim with 400
    assign_appealed = await client.post(
        "/api/v1/officer/assign",
        headers=h_admin,
        json={"officer_id": str(off3_id), "claim_id": claim1_id},
    )
    assert assign_appealed.status_code == 400

    # Reassigning appeal to SUSPENDED officer rejected (422)
    susp_reassign = await client.post(
        f"/api/v1/claims/{claim1_id}/appeals/{appeal_id}/reassign",
        headers=h_admin,
        json={"reviewer_id": str(off_suspended_id)},
    )
    assert susp_reassign.status_code == 422

    # Reassigning appeal to active Officer 3 sends notification to Officer 3
    ok_reassign = await client.post(
        f"/api/v1/claims/{claim1_id}/appeals/{appeal_id}/reassign",
        headers=h_admin,
        json={"reviewer_id": str(off3_id)},
    )
    assert ok_reassign.status_code == 200
    off3_notifs = (
        await db_session.execute(select(Notification).where(Notification.user_id == off3_id))
    ).scalars().all()
    assert any(n.title == "Second-Level Appeal Assigned" for n in off3_notifs)

    # Direct report & contact access during active appeal:
    # - Recused original reviewer (off1): private_details redacted (None) & contact 403
    # - Assigned second-level reviewer (off3): private_details visible & contact 200
    # - Unassigned unrelated officer (off2_avail): private_details redacted & contact 403
    r_off1 = await client.get(f"/api/v1/reports/{found_id}", headers=h_off1)
    assert r_off1.status_code == 200
    assert r_off1.json().get("private_details") is None
    assert (await client.get(f"/api/v1/reports/{found_id}/contact", headers=h_off1)).status_code == 403

    r_off3 = await client.get(f"/api/v1/reports/{found_id}", headers=h_off3)
    assert r_off3.status_code == 200
    assert r_off3.json()["private_details"]["unique_marks"] == secret_clue
    assert (await client.get(f"/api/v1/reports/{found_id}/contact", headers=h_off3)).status_code == 200

    r_off2 = await client.get(f"/api/v1/reports/{found_id}", headers=h_off2)
    assert r_off2.status_code == 200
    assert r_off2.json().get("private_details") is None
    assert (await client.get(f"/api/v1/reports/{found_id}/contact", headers=h_off2)).status_code == 403

    # Overturn MUST be rejected when either report is CANCELLED, CLOSED, EXPIRED, or RECOVERED
    found_db = (await db_session.execute(select(Report).where(Report.id == _uuid.UUID(found_id)))).scalar_one()
    lost_db = (await db_session.execute(select(Report).where(Report.id == _uuid.UUID(lost1_id)))).scalar_one()
    for bad_status in (ReportStatus.CANCELLED, ReportStatus.CLOSED, ReportStatus.EXPIRED, ReportStatus.RECOVERED):
        found_db.status = bad_status
        await db_session.commit()
        bad_ov = await client.post(
            f"/api/v1/claims/{claim1_id}/appeals/{appeal_id}/review",
            headers=h_off3,
            json={"decision": "overturned", "decision_reason": "Attempting overturn on inactive report."},
        )
        assert bad_ov.status_code == 422
        await db_session.refresh(found_db)
        assert found_db.status == bad_status

    found_db.status = ReportStatus.ACTIVE
    lost_db.status = ReportStatus.CLOSED
    await db_session.commit()
    assert (
        await client.post(
            f"/api/v1/claims/{claim1_id}/appeals/{appeal_id}/review",
            headers=h_off3,
            json={"decision": "overturned", "decision_reason": "Attempting overturn on closed lost report."},
        )
    ).status_code == 422
    lost_db.status = ReportStatus.ACTIVE
    await db_session.commit()

    # Overturn blocked when another claim is already APPROVED for the same found report
    from app.models.claim import Claim as ClaimModel

    claim2_db = (await db_session.execute(select(ClaimModel).where(ClaimModel.id == _uuid.UUID(claim2_id)))).scalar_one()
    claim2_db.status = ClaimStatus.APPROVED
    await db_session.commit()
    conflict_ov = await client.post(
        f"/api/v1/claims/{claim1_id}/appeals/{appeal_id}/review",
        headers=h_off3,
        json={"decision": "overturned", "decision_reason": "Should fail due to competing approved claim."},
    )
    assert conflict_ov.status_code == 422
    claim2_db.status = ClaimStatus.PENDING
    await db_session.commit()

    # Overturn succeeds even if notification fails -> restores AIMatch status to CLAIMED
    with patch("app.services.notification_service.NotificationService.create_notification", side_effect=RuntimeError("Push down")):
        ok_ov = await client.post(
            f"/api/v1/claims/{claim1_id}/appeals/{appeal_id}/review",
            headers=h_off3,
            json={"decision": "overturned", "decision_reason": "Verified invoice matches found backpack serial."},
        )
    assert ok_ov.status_code == 200, ok_ov.text
    assert ok_ov.json()["status"] == ClaimStatus.APPROVED.value
    await db_session.refresh(match_obj)
    assert match_obj.status == MatchStatus.CLAIMED

    # Attempting to reassign an already-decided appeal (race/stale caller) must fail cleanly
    stale_reassign = await client.post(
        f"/api/v1/claims/{claim1_id}/appeals/{appeal_id}/reassign",
        headers=h_admin,
        json={"reviewer_id": str(off2_avail_id)},
    )
    assert stale_reassign.status_code == 422

    # Schedule & complete handover -> claim history includes handover_scheduled and handover_completed without duplicates
    sched_res = await client.post(
        "/api/v1/handover/schedule",
        headers=h_c1,
        json={"claim_id": claim1_id, "method": "officer_coordinated", "location_description": "Desk B"},
    )
    assert sched_res.status_code == 201
    handover_id = sched_res.json()["id"]
    comp_res = await client.post(
        f"/api/v1/handover/{handover_id}/confirm",
        headers=h_admin,
        json={"notes": "Handover verified at Desk B"},
    )
    assert comp_res.status_code == 200

    hist = await client.get(f"/api/v1/claims/{claim1_id}/history?page=1&page_size=50", headers=h_admin)
    assert hist.status_code == 200
    actions = [entry["action"] for entry in hist.json()["items"]]
    assert actions.count("handover_scheduled") == 1
    assert actions.count("handover_completed") == 1
    ids = [entry["id"] for entry in hist.json()["items"]]
    assert len(ids) == len(set(ids))

    # _find_independent_reviewer falls back to active officer without profile if no available profile exists
    svc = ClaimService(db_session)
    claim1_db = (await db_session.execute(select(ClaimModel).where(ClaimModel.id == _uuid.UUID(claim1_id)))).scalar_one()
    chosen = await svc._find_independent_reviewer(claim1_db, off2_avail_id)
    assert chosen in (off1_id, off3_id)
    assert chosen != off_suspended_id
