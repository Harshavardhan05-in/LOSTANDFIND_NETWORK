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
