"""
Comprehensive Backend Tests for FindNest Ownership Verification & Secure Reporter Contact Workflow.
"""

from datetime import date
import io
import json
from pathlib import Path
from PIL import Image
import pytest

from app.core.security import create_access_token, hash_password
from app.models.audit import AuditLog
from app.models.category import Category
from app.models.claim import ClaimStatus
from app.models.report import PrivateItemDetail, Report, ReportPhotograph, ReportStatus, ReportType
from app.models.user import AccountStatus, User, UserRole
from app.services.storage_service import StorageService
from sqlalchemy import select


def _make_jpeg_bytes(color: tuple[int, int, int] = (20, 40, 120), with_exif: bool = True) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (64, 64), color)
    if with_exif:
        exif = Image.Exif()
        exif[0x010F] = "SecretPhoneBrand"
        img.save(buf, format="JPEG", exif=exif)
    else:
        img.save(buf, format="JPEG")
    return buf.getvalue()


def _make_pdf_bytes() -> bytes:
    return b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n"


@pytest.mark.asyncio
async def test_reporter_phone_validation_normalization_and_public_redaction(client, db_session):
    """Found reporter phone is validated, normalized, updateable by owner, and NEVER leaked publicly."""
    finder = User(
        email="finder_phone@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Asha",
        last_name="Finder",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    stranger = User(
        email="stranger_phone@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Ravi",
        last_name="Viewer",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    officer = User(
        email="officer_phone@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Surya",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat = Category(name="Electronics", slug="electronics-test", icon="Smartphone")
    db_session.add_all([finder, stranger, officer, cat])
    await db_session.commit()
    await db_session.refresh(finder)
    await db_session.refresh(stranger)
    await db_session.refresh(officer)
    await db_session.refresh(cat)

    finder_headers = {"Authorization": f"Bearer {create_access_token(subject=str(finder.id))}"}
    stranger_headers = {"Authorization": f"Bearer {create_access_token(subject=str(stranger.id))}"}
    officer_headers = {"Authorization": f"Bearer {create_access_token(subject=str(officer.id))}"}

    # 1. Invalid phone rejected cleanly
    bad_res = await client.post(
        "/api/v1/reports/",
        headers=finder_headers,
        json={
            "type": "found",
            "category_id": str(cat.id),
            "item_name": "Sony Earbuds Case",
            "description": "Found black charging case near gate 2",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": date.today().isoformat(),
            "reporter_phone": "12345",
        },
    )
    assert bad_res.status_code == 422

    # 2. Reporter phone submitted on a LOST report is never stored or returned
    lost_phone_res = await client.post(
        "/api/v1/reports/",
        headers=stranger_headers,
        json={
            "type": "lost",
            "category_id": str(cat.id),
            "item_name": "My Lost Earbuds",
            "description": "Lost black earbuds near library",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": date.today().isoformat(),
            "reporter_phone": "+91 9876543210",
        },
    )
    assert lost_phone_res.status_code == 201
    lost_created_id = lost_phone_res.json()["id"]
    lost_contact = await client.get(f"/api/v1/reports/{lost_created_id}/contact", headers=stranger_headers)
    assert lost_contact.status_code == 200
    assert lost_contact.json()["reporter_phone"] is None

    # 3. Valid Indian number formats normalized to +91XXXXXXXXXX and NEVER exposed publicly
    create_res = await client.post(
        "/api/v1/reports/",
        headers=finder_headers,
        json={
            "type": "found",
            "category_id": str(cat.id),
            "item_name": "Silver Laptop Charger",
            "description": "Found USB-C charger at station bench",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": date.today().isoformat(),
            "reporter_phone": "098765-43210",
        },
    )
    assert create_res.status_code == 201
    created_data = create_res.json()
    report_id = created_data["id"]
    assert "reporter_phone" not in created_data
    assert "9876543210" not in json.dumps(created_data)

    # 4. Public GET /reports/, GET /reports/{id}, and /visual search never expose phone
    list_res = await client.get("/api/v1/reports/")
    assert list_res.status_code == 200
    assert "9876543210" not in list_res.text

    detail_res = await client.get(f"/api/v1/reports/{report_id}")
    assert detail_res.status_code == 200
    assert "reporter_phone" not in detail_res.json()
    assert "9876543210" not in detail_res.text

    vis_res = await client.post(
        "/api/v1/search/visual",
        headers=stranger_headers,
        files={"file": ("probe.jpg", _make_jpeg_bytes(with_exif=False), "image/jpeg")},
    )
    assert vis_res.status_code == 200
    assert "9876543210" not in vis_res.text

    # 5. Contact endpoint allowed ONLY for finder owner and Security Officer, forbidden for stranger
    assert (await client.get(f"/api/v1/reports/{report_id}/contact", headers=stranger_headers)).status_code == 403
    assert (await client.get(f"/api/v1/reports/{report_id}/contact")).status_code == 401

    owner_contact = await client.get(f"/api/v1/reports/{report_id}/contact", headers=finder_headers)
    assert owner_contact.status_code == 200
    assert owner_contact.json()["reporter_phone"] == "+919876543210"

    officer_contact = await client.get(f"/api/v1/reports/{report_id}/contact", headers=officer_headers)
    assert officer_contact.status_code == 200
    assert officer_contact.json()["reporter_phone"] == "+919876543210"

    # 6. Finder can update phone (including extensible E.164), still hidden publicly
    patch_res = await client.patch(
        f"/api/v1/reports/{report_id}",
        headers=finder_headers,
        json={"reporter_phone": "+44 7911 123456"},
    )
    assert patch_res.status_code == 200
    assert "7911123456" not in patch_res.text

    updated_contact = await client.get(f"/api/v1/reports/{report_id}/contact", headers=finder_headers)
    assert updated_contact.status_code == 200
    assert updated_contact.json()["reporter_phone"] == "+447911123456"


@pytest.mark.asyncio
async def test_complete_ownership_verification_more_evidence_privacy_and_contact_release(client, db_session):
    """End-to-end verification: submit claim w/ evidence -> privacy checks -> more_evidence_required -> approve -> contact release -> handover -> audit logs."""
    owner_true = User(
        email="true_owner@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Meera",
        last_name="Owner",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    claimant_fake = User(
        email="fake_claimant@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Fake",
        last_name="Claimant",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    finder = User(
        email="good_finder@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Karthik",
        last_name="Finder",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    officer = User(
        email="desk_officer@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Priya",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    finder_officer = User(
        email="finder_officer@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Conflict",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    admin = User(
        email="super_audit@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Audit",
        last_name="Admin",
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    stranger = User(
        email="stranger_v@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Out",
        last_name="Sider",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat = Category(name="Wallets", slug="wallets-verify", icon="Wallet")
    db_session.add_all([owner_true, claimant_fake, finder, officer, finder_officer, admin, stranger, cat])
    await db_session.commit()
    for obj in (owner_true, claimant_fake, finder, officer, finder_officer, admin, stranger, cat):
        await db_session.refresh(obj)

    h_owner = {"Authorization": f"Bearer {create_access_token(subject=str(owner_true.id))}"}
    h_fake = {"Authorization": f"Bearer {create_access_token(subject=str(claimant_fake.id))}"}
    h_finder = {"Authorization": f"Bearer {create_access_token(subject=str(finder.id))}"}
    h_officer = {"Authorization": f"Bearer {create_access_token(subject=str(officer.id))}"}
    h_finder_officer = {"Authorization": f"Bearer {create_access_token(subject=str(finder_officer.id))}"}
    h_admin = {"Authorization": f"Bearer {create_access_token(subject=str(admin.id))}"}
    h_stranger = {"Authorization": f"Bearer {create_access_token(subject=str(stranger.id))}"}

    # Lost report with private_details + Found report with confidential reporter_phone + photo
    lost_rep = Report(
        user_id=owner_true.id,
        type=ReportType.LOST,
        status=ReportStatus.ACTIVE,
        category_id=cat.id,
        item_name="Blue Leather Passport Wallet",
        description="Lost near Secunderabad concourse",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
    )
    fake_lost_rep = Report(
        user_id=claimant_fake.id,
        type=ReportType.LOST,
        status=ReportStatus.ACTIVE,
        category_id=cat.id,
        item_name="Blue Wallet Copy",
        description="Lost near platform 3",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
    )
    found_rep = Report(
        user_id=finder.id,
        type=ReportType.FOUND,
        status=ReportStatus.ACTIVE,
        category_id=cat.id,
        item_name="Blue Wallet Found",
        description="Found blue wallet with boarding pass corner visible",
        state="Telangana",
        district="Hyderabad",
        landmark="Ticket Counter 4",
        reporter_phone="+919988776655",
        event_date=date.today(),
    )
    conflict_found_rep = Report(
        user_id=finder_officer.id,
        type=ReportType.FOUND,
        status=ReportStatus.ACTIVE,
        category_id=cat.id,
        item_name="Officer Found Pouch",
        description="Found zip pouch",
        state="Telangana",
        district="Hyderabad",
        reporter_phone="+919111222333",
        event_date=date.today(),
    )
    db_session.add_all([lost_rep, fake_lost_rep, found_rep, conflict_found_rep])
    await db_session.commit()
    for rep in (lost_rep, fake_lost_rep, found_rep, conflict_found_rep):
        await db_session.refresh(rep)

    priv = PrivateItemDetail(
        report_id=lost_rep.id,
        unique_marks="Initials M.R. stamped inside flap",
        hidden_characteristics="Tiny tear along inner stitch SN-WALLET-778",
        confidential_clues="Contains student metro card ending 4421",
    )
    found_photo = ReportPhotograph(
        report_id=found_rep.id,
        file_path="reports/found_wallet.jpg",
        file_url="/uploads/reports/found_wallet.jpg",
        order=0,
        is_primary=True,
        content_type="image/jpeg",
        file_size=1024,
    )
    lost_id = str(lost_rep.id)
    fake_lost_id = str(fake_lost_rep.id)
    found_id = str(found_rep.id)
    conflict_found_id = str(conflict_found_rep.id)

    db_session.add_all([priv, found_photo])
    await db_session.commit()
    db_session.expire_all()

    # 1. True owner submits claim WITH private JPEG (with EXIF) + PDF proof via multipart endpoint
    submit_res = await client.post(
        "/api/v1/claims/submit-with-evidence",
        headers=h_owner,
        data={
            "lost_report_id": lost_id,
            "found_report_id": found_id,
            "ownership_clues": "Stamped initials M.R. inside inner coin pocket and metro card 4421",
            "evidence_type": "purchase_receipt",
        },
        files=[
            ("files", ("receipt.pdf", _make_pdf_bytes(), "application/pdf")),
            ("files", ("wallet_exif.jpg", _make_jpeg_bytes(with_exif=True), "image/jpeg")),
        ],
    )
    assert submit_res.status_code == 201
    claim_data = submit_res.json()
    claim_id = claim_data["id"]
    assert claim_data["status"] == "pending"
    assert claim_data["reporter_contact"] is None
    assert len(claim_data["evidence"]) >= 2

    # Verify private evidence files are NOT stored inside public /uploads directory
    file_ev = next(ev for ev in claim_data["evidence"] if ev.get("file_url"))
    private_file_url = file_ev["file_url"]
    assert "/uploads/" not in private_file_url
    assert private_file_url.startswith(f"/api/v1/claims/{claim_id}/evidence/")

    upload_dir_files = [p.name for p in StorageService.get_upload_base_dir().rglob("*") if p.is_file()]
    private_dir_files = [p.name for p in StorageService.get_private_evidence_base_dir().rglob("*") if p.is_file()]
    assert len(private_dir_files) >= 2
    assert not any(name in upload_dir_files for name in private_dir_files)

    # Verify EXIF was stripped from stored JPEG evidence
    stored_jpg_path = next(p for p in StorageService.get_private_evidence_base_dir().rglob("*.jpg"))
    with Image.open(stored_jpg_path) as saved_img:
        assert not saved_img.getexif().get(0x010F)

    # 2. Fake claimant submits competing claim
    fake_claim_res = await client.post(
        "/api/v1/claims/submit-with-evidence",
        headers=h_fake,
        data={
            "lost_report_id": fake_lost_id,
            "found_report_id": found_id,
            "ownership_clues": "Maybe some coins inside the pocket",
            "evidence_type": "ownership_proof",
        },
    )
    assert fake_claim_res.status_code == 201
    fake_claim_id = fake_claim_res.json()["id"]

    # 3. Privacy boundaries BEFORE officer approval:
    # - True claimant CANNOT view reporter-contact before approval -> 403
    assert (await client.get(f"/api/v1/claims/{claim_id}/reporter-contact", headers=h_owner)).status_code == 403
    # - Finder sees redacted claim response WITHOUT claimant private evidence/answers/lost private_details
    finder_view = await client.get(f"/api/v1/claims/{claim_id}", headers=h_finder)
    assert finder_view.status_code == 200
    assert finder_view.json()["evidence"] == []
    assert finder_view.json()["answers"] == []
    assert "4421" not in finder_view.text
    assert "SN-WALLET-778" not in finder_view.text
    # - Finder & Stranger get 403 on private evidence file download endpoint
    assert (await client.get(private_file_url, headers=h_finder)).status_code == 403
    assert (await client.get(private_file_url, headers=h_stranger)).status_code == 403
    # - Claimant can view their own private proof file -> 200
    owner_dl = await client.get(private_file_url, headers=h_owner)
    assert owner_dl.status_code == 200
    assert owner_dl.content.startswith(b"%PDF-")

    # 4. Officer workbench exposes Lost private_details, Found photos, Found private mobile, AND private evidence
    cases_res = await client.get("/api/v1/officer/cases", headers=h_officer)
    assert cases_res.status_code == 200
    officer_claim = next(c for c in cases_res.json() if c["id"] == claim_id)
    assert officer_claim["lost_report"]["private_details"]["hidden_characteristics"] == "Tiny tear along inner stitch SN-WALLET-778"
    assert officer_claim["found_report"]["reporter_phone"] == "+919988776655"
    assert len(officer_claim["found_report"]["photographs"]) == 1
    assert len(officer_claim["evidence"]) >= 2
    assert (await client.get(private_file_url, headers=h_officer)).status_code == 200

    # 5. Conflict-of-interest guard: officer who is also finder cannot adjudicate their own claim
    conflict_claim = await client.post(
        "/api/v1/claims/submit-with-evidence",
        headers=h_owner,
        data={
            "lost_report_id": lost_id,
            "found_report_id": conflict_found_id,
            "ownership_clues": "Zip pouch belongs to me with bus pass",
        },
    )
    assert conflict_claim.status_code == 201
    conflict_res = await client.patch(
        f"/api/v1/claims/{conflict_claim.json()['id']}/review",
        headers=h_finder_officer,
        json={"status": "approved", "officer_notes": "Self-approving finder"},
    )
    assert conflict_res.status_code == 403

    # 6. Handover scheduling is BLOCKED while claim is unapproved
    blocked_handover = await client.post(
        "/api/v1/handover/schedule",
        headers=h_owner,
        json={"claim_id": claim_id, "method": "officer_coordinated"},
    )
    assert blocked_handover.status_code == 400

    # 7. Officer requests additional evidence -> MORE_EVIDENCE_REQUIRED -> claimant submits extra evidence -> UNDER_REVIEW
    req_more = await client.patch(
        f"/api/v1/claims/{claim_id}/review",
        headers=h_officer,
        json={
            "status": "more_evidence_required",
            "officer_notes": "Please provide close-up photo of metro card receipt",
        },
    )
    assert req_more.status_code == 200
    assert req_more.json()["status"] == "more_evidence_required"
    # Still NO reporter_contact while MORE_EVIDENCE_REQUIRED
    assert (await client.get(f"/api/v1/claims/{claim_id}/reporter-contact", headers=h_owner)).status_code == 403

    # Unauthorized user cannot submit additional evidence on someone else's claim
    unauth_extra = await client.post(
        f"/api/v1/claims/{claim_id}/evidence",
        headers=h_fake,
        data={"evidence_type": "supporting_document", "description": "Hijack attempt"},
    )
    assert unauth_extra.status_code == 403

    # Claimant submits secondary PDF proof -> history preserved, status transitions to UNDER_REVIEW
    extra_res = await client.post(
        f"/api/v1/claims/{claim_id}/evidence",
        headers=h_owner,
        data={"evidence_type": "supporting_document", "description": "Metro pass recharge statement"},
        files=[("files", ("metro_statement.pdf", _make_pdf_bytes(), "application/pdf"))],
    )
    assert extra_res.status_code == 201
    extra_json = extra_res.json()
    assert extra_json["status"] == "under_review"
    assert len(extra_json["evidence"]) == len(claim_data["evidence"]) + 1

    # 8. Officer REJECTS fake claimant and APPROVES genuine claimant
    rej_res = await client.patch(
        f"/api/v1/claims/{fake_claim_id}/review",
        headers=h_officer,
        json={"status": "rejected", "rejection_reason": "Unable to name initials or metro card digits"},
    )
    assert rej_res.status_code == 200
    assert rej_res.json()["status"] == "rejected"
    assert rej_res.json()["reporter_contact"] is None
    assert (await client.get(f"/api/v1/claims/{fake_claim_id}/reporter-contact", headers=h_fake)).status_code == 403

    app_res = await client.patch(
        f"/api/v1/claims/{claim_id}/review",
        headers=h_officer,
        json={"status": "approved", "officer_notes": "Initials and receipt verified."},
    )
    assert app_res.status_code == 200
    app_json = app_res.json()
    assert app_json["status"] == "approved"
    assert app_json["reporter_contact"]["reporter_phone"] == "+919988776655"
    assert app_json["reporter_contact"]["reporter_name"] == "Karthik Finder"

    # True claimant can now retrieve reporter contact; rejected claimant & stranger still get 403
    owner_rc = await client.get(f"/api/v1/claims/{claim_id}/reporter-contact", headers=h_owner)
    assert owner_rc.status_code == 200
    assert owner_rc.json()["reporter_phone"] == "+919988776655"
    assert (await client.get(f"/api/v1/claims/{claim_id}/reporter-contact", headers=h_stranger)).status_code == 403
    assert (await client.get(f"/api/v1/claims/{claim_id}/reporter-contact", headers=h_fake)).status_code == 403

    # 9. Handover schedule + dual confirmation completes recovery cleanly
    sched_res = await client.post(
        "/api/v1/handover/schedule",
        headers=h_owner,
        json={
            "claim_id": claim_id,
            "method": "officer_coordinated",
            "location_description": "Secunderabad Desk 1",
        },
    )
    assert sched_res.status_code == 201
    handover_id = sched_res.json()["id"]

    c1 = await client.post(f"/api/v1/handover/{handover_id}/confirm", headers=h_owner, json={"notes": "Received wallet"})
    assert c1.status_code == 200
    c2 = await client.post(f"/api/v1/handover/{handover_id}/confirm", headers=h_finder, json={"notes": "Handed wallet"})
    assert c2.status_code == 200
    assert c2.json()["status"] == "completed"

    # 10. Audit trail verified (and blocked for non-admin users)
    assert (await client.get("/api/v1/admin/audit-logs", headers=h_owner)).status_code == 403
    audit_res = await client.get("/api/v1/admin/audit-logs?limit=100", headers=h_admin)
    assert audit_res.status_code == 200
    actions = {row["action"] for row in audit_res.json()}
    assert {
        "claim_submitted",
        "claim_additional_evidence_submitted",
        "claim_more_evidence_requested",
        "claim_rejected",
        "claim_approved",
        "handover_scheduled",
        "handover_completed",
    }.issubset(actions)
