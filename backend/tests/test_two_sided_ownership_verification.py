"""
Comprehensive Backend Tests for Two-Sided Hidden-Details Ownership Verification.

Covers all 13 required scenarios:
1. Finder submits a Found report with hidden details (and updates them safely).
2. Claimant submits independent hidden details (multiple claimants isolated).
3. Admin and authorized Security Officer access both sets of hidden details.
4. Claimant cannot access Found Owner hidden details.
5. Public users cannot access either party's private information.
6. Unrelated users cannot access claimant answers or evidence.
7. Unauthorized officers cannot access restricted cases assigned to another officer.
8. Officer can request additional evidence.
9. Claimant can submit additional evidence without losing previous evidence.
10. Officer can approve or reject a claim with a reason.
11. Officer cannot review or view counterparty secrets for their own claim or Found report.
12. Reporter-contact and handover protections continue working.
13. Private details never leak through public APIs, claim responses, or audit logs.
"""

from datetime import date
import io
import json
import uuid
from PIL import Image
import pytest

from app.core.security import create_access_token, hash_password
from app.models.category import Category
from app.models.claim import ClaimStatus, VerificationQuestion
from app.models.user import AccountStatus, User, UserRole


def _pdf_bytes(label: str = "proof") -> bytes:
    return f"%PDF-1.4\n% {label}\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n".encode("utf-8")


def _jpeg_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (48, 48), (40, 80, 120)).save(buf, format="JPEG")
    return buf.getvalue()


@pytest.mark.asyncio
async def test_two_sided_hidden_details_full_lifecycle_and_isolation(client, db_session):
    """End-to-end verification of two-sided hidden details, privacy redaction, officer scoping, and handover."""
    finder = User(
        email="twoside_finder@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Arjun",
        last_name="Finder",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    claimant_a = User(
        email="twoside_claimant_a@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Divya",
        last_name="Owner",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    claimant_b = User(
        email="twoside_claimant_b@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Vikram",
        last_name="OtherClaimant",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    unrelated = User(
        email="twoside_unrelated@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Neha",
        last_name="Stranger",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    officer_a = User(
        email="twoside_officer_a@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Rohan",
        last_name="OfficerA",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    officer_b = User(
        email="twoside_officer_b@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Kiran",
        last_name="OfficerB",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    admin = User(
        email="twoside_admin@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Super",
        last_name="Admin",
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat = Category(name="Bags", slug="bags-twoside", icon="Briefcase")
    db_session.add_all([finder, claimant_a, claimant_b, unrelated, officer_a, officer_b, admin, cat])
    await db_session.commit()
    for obj in (finder, claimant_a, claimant_b, unrelated, officer_a, officer_b, admin, cat):
        await db_session.refresh(obj)

    h_finder = {"Authorization": f"Bearer {create_access_token(subject=str(finder.id))}"}
    h_a = {"Authorization": f"Bearer {create_access_token(subject=str(claimant_a.id))}"}
    h_b = {"Authorization": f"Bearer {create_access_token(subject=str(claimant_b.id))}"}
    h_unrelated = {"Authorization": f"Bearer {create_access_token(subject=str(unrelated.id))}"}
    h_off_a = {"Authorization": f"Bearer {create_access_token(subject=str(officer_a.id))}"}
    h_off_b = {"Authorization": f"Bearer {create_access_token(subject=str(officer_b.id))}"}
    h_admin = {"Authorization": f"Bearer {create_access_token(subject=str(admin.id))}"}

    finder_secret_mark = "FINDER-ONLY-MARK-991X"
    finder_secret_contents = "FINDER-ONLY-CONTENTS-BOOK-314"
    finder_updated_clue = "FINDER-UPDATED-ZIPPER-772"
    lost_secret_clue = "CLAIMANT-A-LOST-SECRET-558"
    claim_a_answer = "CLAIMANT-A-ANSWER-CODE-1234"
    claim_b_answer = "CLAIMANT-B-WRONG-GUESS-0000"

    # 1. Finder submits Found report WITH hidden details via API
    found_res = await client.post(
        "/api/v1/reports/",
        headers=h_finder,
        json={
            "type": "found",
            "category_id": str(cat.id),
            "item_name": "Navy Canvas Backpack",
            "brand": "Wildcraft",
            "color": "Navy Blue",
            "description": "Found navy backpack near main auditorium seating",
            "state": "Telangana",
            "district": "Hyderabad",
            "landmark": "Main Auditorium",
            "reporter_phone": "+91 9848012345",
            "event_date": date.today().isoformat(),
            "private_details": {
                "unique_marks": finder_secret_mark,
                "contents_description": finder_secret_contents,
                "hidden_characteristics": "Torn inner mesh pocket",
                "confidential_clues": "Initial clue before update",
            },
        },
    )
    assert found_res.status_code == 201, found_res.text
    found_data = found_res.json()
    found_id = found_data["id"]
    # Finder (owner) receives their own saved hidden details
    assert found_data["private_details"]["unique_marks"] == finder_secret_mark

    # Finder updates hidden details safely via PATCH
    patch_found = await client.patch(
        f"/api/v1/reports/{found_id}",
        headers=h_finder,
        json={
            "private_details": {
                "confidential_clues": finder_updated_clue,
            }
        },
    )
    assert patch_found.status_code == 200, patch_found.text
    patched_priv = patch_found.json()["private_details"]
    assert patched_priv["unique_marks"] == finder_secret_mark  # preserved
    assert patched_priv["contents_description"] == finder_secret_contents  # preserved
    assert patched_priv["confidential_clues"] == finder_updated_clue  # updated

    # Add a verification question linked to the found report (also verifies VerificationQuestion.report_id fix)
    vq = VerificationQuestion(
        report_id=uuid.UUID(found_id),
        question_text="What book is inside the front pocket?",
        display_order=0,
    )
    db_session.add(vq)
    await db_session.commit()
    await db_session.refresh(vq)
    vq_id = str(vq.id)

    # Create Lost reports for Claimant A and Claimant B
    lost_a_res = await client.post(
        "/api/v1/reports/",
        headers=h_a,
        json={
            "type": "lost",
            "category_id": str(cat.id),
            "item_name": "Navy Wildcraft Bag",
            "brand": "Wildcraft",
            "color": "Navy Blue",
            "description": "Lost my navy backpack after seminar",
            "state": "Telangana",
            "district": "Hyderabad",
            "landmark": "Main Auditorium",
            "event_date": date.today().isoformat(),
            "private_details": {
                "unique_marks": lost_secret_clue,
            },
        },
    )
    assert lost_a_res.status_code == 201
    lost_a_id = lost_a_res.json()["id"]

    lost_b_res = await client.post(
        "/api/v1/reports/",
        headers=h_b,
        json={
            "type": "lost",
            "category_id": str(cat.id),
            "item_name": "Blue Backpack",
            "brand": "Wildcraft",
            "color": "Blue",
            "description": "Missing blue college backpack near hall",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": date.today().isoformat(),
        },
    )
    assert lost_b_res.status_code == 201
    lost_b_id = lost_b_res.json()["id"]

    # 2. Both Claimant A and Claimant B submit independent claims with answers & evidence
    claim_a_res = await client.post(
        "/api/v1/claims/submit-with-evidence",
        headers=h_a,
        data={
            "lost_report_id": lost_a_id,
            "found_report_id": found_id,
            "ownership_clues": "Navy bag with torn inner pocket and zipper tag 772",
            "evidence_type": "purchase_receipt",
            "answers_json": json.dumps([{"question_id": vq_id, "answer_text": claim_a_answer}]),
        },
        files=[("files", ("bag_receipt.pdf", _pdf_bytes("A"), "application/pdf"))],
    )
    assert claim_a_res.status_code == 201, claim_a_res.text
    claim_a_data = claim_a_res.json()
    claim_a_id = claim_a_data["id"]

    claim_b_res = await client.post(
        "/api/v1/claims/submit-with-evidence",
        headers=h_b,
        data={
            "lost_report_id": lost_b_id,
            "found_report_id": found_id,
            "ownership_clues": "Generic blue backpack with notebooks",
            "evidence_type": "ownership_proof",
            "answers_json": json.dumps([{"question_id": vq_id, "answer_text": claim_b_answer}]),
        },
    )
    assert claim_b_res.status_code == 201, claim_b_res.text
    claim_b_id = claim_b_res.json()["id"]

    # 4 & 13. Claimants NEVER see Found Owner's hidden details (nor each other's answers)
    for secret in (finder_secret_mark, finder_secret_contents, finder_updated_clue):
        assert secret not in claim_a_res.text
        assert secret not in claim_b_res.text
    assert claim_a_data["found_report"]["private_details"] is None
    assert claim_b_res.json()["found_report"]["private_details"] is None
    assert claim_a_answer not in claim_b_res.text
    assert claim_b_answer not in claim_a_res.text

    # 5. Public users CANNOT see either party's private details
    pub_list = await client.get("/api/v1/reports/")
    pub_found = await client.get(f"/api/v1/reports/{found_id}")
    pub_lost = await client.get(f"/api/v1/reports/{lost_a_id}")
    pub_search = await client.get("/api/v1/search/text?q=Auditorium")
    pub_visual = await client.post(
        "/api/v1/search/visual",
        files={"file": ("query.jpg", _jpeg_bytes(), "image/jpeg")},
    )
    for resp in (pub_list, pub_found, pub_lost, pub_search, pub_visual):
        assert resp.status_code == 200
        for secret in (
            finder_secret_mark,
            finder_secret_contents,
            finder_updated_clue,
            lost_secret_clue,
            "9848012345",
        ):
            assert secret not in resp.text

    # Matches API never leaks counterparty private details to claimant
    matches_a = await client.get("/api/v1/matches/", headers=h_a)
    assert matches_a.status_code == 200
    assert finder_secret_mark not in matches_a.text
    assert finder_secret_contents not in matches_a.text
    assert finder_updated_clue not in matches_a.text

    # 6. Unrelated user and Claimant B CANNOT access Claimant A's claim or evidence file
    ev_a_url = next(ev["file_url"] for ev in claim_a_data["evidence"] if ev.get("file_url"))
    assert (await client.get(f"/api/v1/claims/{claim_a_id}", headers=h_unrelated)).status_code == 403
    assert (await client.get(ev_a_url, headers=h_unrelated)).status_code == 403
    assert (await client.get(f"/api/v1/claims/{claim_a_id}", headers=h_b)).status_code == 403
    assert (await client.get(ev_a_url, headers=h_b)).status_code == 403

    # Finder CANNOT see Claimant A's answers, private evidence, or lost report private details
    finder_claim_view = await client.get(f"/api/v1/claims/{claim_a_id}", headers=h_finder)
    assert finder_claim_view.status_code == 200
    assert finder_claim_view.json()["evidence"] == []
    assert finder_claim_view.json()["answers"] == []
    assert claim_a_answer not in finder_claim_view.text
    assert lost_secret_clue not in finder_claim_view.text
    assert (await client.get(ev_a_url, headers=h_finder)).status_code == 403

    # 3. Assign Claim A to Officer A -> Officer A & Admin can access BOTH sets of hidden details
    assign_res = await client.post(
        "/api/v1/officer/assign",
        headers=h_admin,
        json={"officer_id": str(officer_a.id), "claim_id": claim_a_id, "notes": "Primary reviewer"},
    )
    assert assign_res.status_code == 201

    off_a_cases = await client.get("/api/v1/officer/cases", headers=h_off_a)
    assert off_a_cases.status_code == 200
    case_a = next(c for c in off_a_cases.json() if c["id"] == claim_a_id)
    assert case_a["found_report"]["private_details"]["unique_marks"] == finder_secret_mark
    assert case_a["found_report"]["private_details"]["contents_description"] == finder_secret_contents
    assert case_a["found_report"]["private_details"]["confidential_clues"] == finder_updated_clue
    assert case_a["lost_report"]["private_details"]["unique_marks"] == lost_secret_clue
    assert case_a["answers"][0]["answer_text"] == claim_a_answer
    assert len(case_a["evidence"]) == 1
    assert (await client.get(ev_a_url, headers=h_off_a)).status_code == 200

    # Admin sees both sets via /api/v1/claims?all=true and /api/v1/claims/{id}
    admin_claim_detail = await client.get(f"/api/v1/claims/{claim_a_id}", headers=h_admin)
    assert admin_claim_detail.status_code == 200
    assert admin_claim_detail.json()["found_report"]["private_details"]["unique_marks"] == finder_secret_mark
    assert admin_claim_detail.json()["answers"][0]["answer_text"] == claim_a_answer

    admin_claims_list = await client.get("/api/v1/claims/?all=true", headers=h_admin)
    assert admin_claims_list.status_code == 200
    admin_item_a = next(c for c in admin_claims_list.json()["items"] if c["id"] == claim_a_id)
    assert admin_item_a["found_report"]["private_details"]["confidential_clues"] == finder_updated_clue

    # 7. Unauthorized Officer B CANNOT access, download evidence for, or review Officer A's restricted case
    assert (await client.get(f"/api/v1/claims/{claim_a_id}", headers=h_off_b)).status_code == 403
    assert (await client.get(ev_a_url, headers=h_off_b)).status_code == 403
    assert (
        await client.patch(
            f"/api/v1/claims/{claim_a_id}/review",
            headers=h_off_b,
            json={"status": "approved", "officer_notes": "Unauthorized attempt"},
        )
    ).status_code == 403
    off_b_cases = await client.get("/api/v1/officer/cases", headers=h_off_b)
    assert off_b_cases.status_code == 200
    assert not any(c["id"] == claim_a_id for c in off_b_cases.json())

    # Also verify Officer B cannot bypass restricted access via report/contact endpoints when Claim B is assigned to Officer A too
    await client.post(
        "/api/v1/officer/assign",
        headers=h_admin,
        json={"officer_id": str(officer_a.id), "claim_id": claim_b_id, "notes": "Assign claim B to A"},
    )
    off_b_rep_peek = await client.get(f"/api/v1/reports/{found_id}", headers=h_off_b)
    assert off_b_rep_peek.status_code == 200
    assert off_b_rep_peek.json()["private_details"] is None
    assert (await client.get(f"/api/v1/reports/{found_id}/contact", headers=h_off_b)).status_code == 403

    # 8 & 9. Officer A requests more evidence; Claimant A submits extra proof preserving previous records
    req_more = await client.patch(
        f"/api/v1/claims/{claim_a_id}/review",
        headers=h_off_a,
        json={"status": "more_evidence_required", "officer_notes": "Upload photo of purchase tag"},
    )
    assert req_more.status_code == 200
    assert req_more.json()["status"] == ClaimStatus.MORE_EVIDENCE_REQUIRED.value

    extra_res = await client.post(
        f"/api/v1/claims/{claim_a_id}/evidence",
        headers=h_a,
        data={"evidence_type": "item_photo", "description": "Original bag tag photo"},
        files=[("files", ("tag.jpg", _jpeg_bytes(), "image/jpeg"))],
    )
    assert extra_res.status_code == 201
    extra_data = extra_res.json()
    assert extra_data["status"] == ClaimStatus.UNDER_REVIEW.value
    assert len(extra_data["evidence"]) == 2
    assert len(extra_data["answers"]) == 1
    assert extra_data["answers"][0]["answer_text"] == claim_a_answer
    # Still NO found owner hidden details after submitting extra evidence
    assert finder_secret_mark not in extra_res.text

    # 10. Officer A rejects Claimant B with reason and approves Claimant A
    rej_b = await client.patch(
        f"/api/v1/claims/{claim_b_id}/review",
        headers=h_off_a,
        json={"status": "rejected", "rejection_reason": "Answers did not match found item records"},
    )
    assert rej_b.status_code == 200
    assert rej_b.json()["status"] == ClaimStatus.REJECTED.value
    assert rej_b.json()["rejection_reason"] == "Answers did not match found item records"
    assert (await client.get(f"/api/v1/claims/{claim_b_id}/reporter-contact", headers=h_b)).status_code == 403

    # Reporter contact blocked BEFORE approval
    assert (await client.get(f"/api/v1/claims/{claim_a_id}/reporter-contact", headers=h_a)).status_code == 403
    # Handover blocked BEFORE approval
    assert (
        await client.post(
            "/api/v1/handover/schedule",
            headers=h_a,
            json={"claim_id": claim_a_id, "method": "officer_coordinated"},
        )
    ).status_code == 400

    app_a = await client.patch(
        f"/api/v1/claims/{claim_a_id}/review",
        headers=h_off_a,
        json={"status": "approved", "officer_notes": "Both sides verified manually"},
    )
    assert app_a.status_code == 200
    assert app_a.json()["status"] == ClaimStatus.APPROVED.value

    # 12. After approval, Claimant A gets reporter contact and can complete handover — STILL NO found hidden details
    rc_a = await client.get(f"/api/v1/claims/{claim_a_id}/reporter-contact", headers=h_a)
    assert rc_a.status_code == 200
    assert rc_a.json()["reporter_phone"] == "+919848012345"

    claim_a_after = await client.get(f"/api/v1/claims/{claim_a_id}", headers=h_a)
    assert claim_a_after.status_code == 200
    assert claim_a_after.json()["found_report"]["private_details"] is None
    assert finder_secret_mark not in claim_a_after.text

    sched = await client.post(
        "/api/v1/handover/schedule",
        headers=h_a,
        json={"claim_id": claim_a_id, "method": "officer_coordinated", "location_description": "Desk 2"},
    )
    assert sched.status_code == 201
    ho_id = sched.json()["id"]
    assert (await client.post(f"/api/v1/handover/{ho_id}/confirm", headers=h_a, json={"notes": "Received"})).status_code == 200
    done = await client.post(f"/api/v1/handover/{ho_id}/confirm", headers=h_finder, json={"notes": "Delivered"})
    assert done.status_code == 200
    assert done.json()["status"] == "completed"

    # 13. Audit logs record private-detail actions WITHOUT leaking secret text values
    audit_res = await client.get("/api/v1/admin/audit-logs?limit=200", headers=h_admin)
    assert audit_res.status_code == 200
    audit_text = audit_res.text
    actions = {entry["action"] for entry in audit_res.json()}
    assert "report_private_details_recorded" in actions
    assert "report_private_details_updated" in actions
    for secret in (
        finder_secret_mark,
        finder_secret_contents,
        finder_updated_clue,
        lost_secret_clue,
        claim_a_answer,
        claim_b_answer,
    ):
        assert secret not in audit_text


@pytest.mark.asyncio
async def test_officer_conflict_of_interest_blocks_review_and_counterparty_secrets(client, db_session):
    """An officer who is a claimant or found-report owner cannot review OR view counterparty private details."""
    officer_finder = User(
        email="conflict_finder_off@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Officer",
        last_name="Finder",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    officer_claimant = User(
        email="conflict_claimant_off@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Officer",
        last_name="Claimant",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat = Category(name="Electronics2", slug="electronics-conflict", icon="Smartphone")
    db_session.add_all([officer_finder, officer_claimant, cat])
    await db_session.commit()
    for obj in (officer_finder, officer_claimant, cat):
        await db_session.refresh(obj)

    h_off_finder = {"Authorization": f"Bearer {create_access_token(subject=str(officer_finder.id))}"}
    h_off_claimant = {"Authorization": f"Bearer {create_access_token(subject=str(officer_claimant.id))}"}

    found_secret = "CONF-FOUND-SECRET-8842"
    claimant_secret = "CONF-CLAIMANT-SECRET-7719"

    found_res = await client.post(
        "/api/v1/reports/",
        headers=h_off_finder,
        json={
            "type": "found",
            "category_id": str(cat.id),
            "item_name": "Black Smart Watch",
            "description": "Found watch at station entrance",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": date.today().isoformat(),
            "private_details": {"unique_marks": found_secret},
        },
    )
    assert found_res.status_code == 201
    found_id = found_res.json()["id"]

    lost_res = await client.post(
        "/api/v1/reports/",
        headers=h_off_claimant,
        json={
            "type": "lost",
            "category_id": str(cat.id),
            "item_name": "Smart Watch",
            "description": "Lost black smart watch near entrance",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": date.today().isoformat(),
            "private_details": {"unique_marks": claimant_secret},
        },
    )
    assert lost_res.status_code == 201
    lost_id = lost_res.json()["id"]

    claim_res = await client.post(
        "/api/v1/claims/submit-with-evidence",
        headers=h_off_claimant,
        data={
            "lost_report_id": lost_id,
            "found_report_id": found_id,
            "ownership_clues": "Claimant evidence text secret-ev-441",
            "evidence_type": "ownership_proof",
        },
        files=[("files", ("watch_proof.pdf", _pdf_bytes("watch"), "application/pdf"))],
    )
    assert claim_res.status_code == 201
    claim_id = claim_res.json()["id"]
    ev_url = next(ev["file_url"] for ev in claim_res.json()["evidence"] if ev.get("file_url"))

    # Conflicted claimant-officer CANNOT review, CANNOT view found owner's secret via claim OR report API
    assert (
        await client.patch(
            f"/api/v1/claims/{claim_id}/review",
            headers=h_off_claimant,
            json={"status": "approved", "officer_notes": "Self approve"},
        )
    ).status_code == 403
    claimant_off_view = await client.get(f"/api/v1/claims/{claim_id}", headers=h_off_claimant)
    assert claimant_off_view.status_code == 200
    assert found_secret not in claimant_off_view.text
    report_off_peek = await client.get(f"/api/v1/reports/{found_id}", headers=h_off_claimant)
    assert report_off_peek.status_code == 200
    assert report_off_peek.json()["private_details"] is None
    assert (await client.get(f"/api/v1/reports/{found_id}/contact", headers=h_off_claimant)).status_code == 403

    # Neither conflicted officer may assign the claim to themselves or reassign it
    assert (
        await client.post(
            "/api/v1/officer/assign",
            headers=h_off_claimant,
            json={"officer_id": str(officer_claimant.id), "claim_id": claim_id},
        )
    ).status_code == 403
    assert (
        await client.post(
            "/api/v1/officer/assign",
            headers=h_off_finder,
            json={"officer_id": str(officer_finder.id), "claim_id": claim_id},
        )
    ).status_code == 403

    # Conflicted finder-officer CANNOT review, CANNOT view claimant's secret/evidence
    assert (
        await client.patch(
            f"/api/v1/claims/{claim_id}/review",
            headers=h_off_finder,
            json={"status": "approved", "officer_notes": "Self adjudicate"},
        )
    ).status_code == 403
    finder_off_view = await client.get(f"/api/v1/claims/{claim_id}", headers=h_off_finder)
    assert finder_off_view.status_code == 200
    assert finder_off_view.json()["evidence"] == []
    assert claimant_secret not in finder_off_view.text
    assert "secret-ev-441" not in finder_off_view.text
    assert (await client.get(ev_url, headers=h_off_finder)).status_code == 403
