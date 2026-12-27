"""
FindNest Phase 2 Audit Fixes Regression Tests.

Covers:
- P1-A & P2-F: Explicit frontend category slugs, subcategories, and fallback resolution.
- P1-B: OfficerService.assign_case() rejects inactive/suspended/deactivated/deleted/missing officers.
- P1-C: Settings production secret validation (without leaking values).
- P2-A: Multi-file upload rollback & disk cleanup in submit_claim_with_evidence and submit_additional_evidence.
- P2-B: list_user_claims() unassigned appeal visibility & recusal for SECURITY_OFFICER.
- P2-C: Alembic env.py explicit URL override on disposable local SQLite (never production).
- P2-D: ReportService.create_report() rejects unknown category IDs (no silent fallback / auto-create).
- P2-E: submit_claim() validates external evidence URL schemes (HTTPS only).
- P3-1: assigned_officer_id redacted for non-staff viewers.
"""

from __future__ import annotations

import uuid
from datetime import date
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import func, select

from app.core.config import Settings
from app.core.security import create_access_token, hash_password
from app.models.category import Category
from app.models.claim import AppealStatus, Claim, ClaimAppeal, ClaimEvidence, ClaimStatus
from app.models.report import Report, ReportStatus, ReportType
from app.models.user import AccountStatus, User, UserRole
from app.services.storage_service import StorageService
from app.services.verification_question_service import resolve_template_bucket


def _pdf_bytes(label: str = "phase2") -> bytes:
    return (
        f"%PDF-1.4\n% {label}\n1 0 obj\n<< /Type /Catalog >>\nendobj\n"
        f"trailer\n<< /Root 1 0 R >>\n%%EOF\n"
    ).encode("utf-8")


# ── P1-A & P2-F: Category-to-Template Bucket Mapping ─────────────────────────


def test_all_frontend_top_level_categories_and_subcategories_map_correctly():
    """Every top-level slug from frontend/src/lib/constants.ts plus key subcategories map accurately."""
    expected_top_level = {
        ("electronics", "Electronics"): "electronics",
        ("bags-luggage", "Bags & Luggage"): "bags",
        ("wallets-money", "Wallets & Money"): "wallets",
        ("documents-ids", "Documents & IDs"): "documents",
        ("jewellery-watches", "Jewellery & Watches"): "jewellery",
        ("keys", "Keys"): "keys",
        ("clothing-accessories", "Clothing & Accessories"): "clothing",
        ("books-stationery", "Books & Stationery"): "books",
        ("vehicles-accessories", "Vehicles & Accessories"): "vehicles",
        ("other", "Other / Miscellaneous"): "default",
    }
    for (slug, name), expected_bucket in expected_top_level.items():
        assert resolve_template_bucket(slug, name) == expected_bucket, f"Failed for {slug}"

    expected_subcategories = {
        ("keyboard", "Mechanical Keyboard"): "electronics",
        ("phone-charger", "Phone Charger"): "electronics",
        ("headphones", "Headphones"): "electronics",
        ("earphones", "Earphones"): "electronics",
        ("car-keys", "Car Keys"): "keys",
        ("identity-card", "Identity Card"): "documents",
        ("driving-license", "Driving License"): "documents",
        ("bridal-wear", "Bridal Wear"): "clothing",
        ("eyewear", "Eyewear"): "clothing",
        ("sports-shoes", "Sports Shoes"): "clothing",
        ("solid-gold-coins", "Solid Gold Coins"): "jewellery",
        ("smart-watch", "Smart Watch"): "jewellery",
        ("video-games", "Video Games"): "default",
        ("kids-toys", "Kids Toys"): "default",
        ("toys", "Toys"): "default",
        ("sports-equipment", "Sports Equipment"): "default",
        ("water-bottle", "Water Bottle"): "default",
    }
    for (slug, name), expected_bucket in expected_subcategories.items():
        assert resolve_template_bucket(slug, name) == expected_bucket, f"Failed for {slug}"


# ── P1-C: Production Secret Validation ────────────────────────────────────────


def test_production_secret_validation_guards_defaults_without_leaking_values():
    """Dev allows defaults; production rejects insecure/missing secrets safely; strong secrets pass."""
    # Development / test defaults continue working
    dev_settings = Settings(_env_file=None, APP_ENV="development", ENVIRONMENT="development")
    assert dev_settings.is_production is False

    # Production with default secrets rejected (error lists variable names, never values)
    with pytest.raises(ValueError) as exc_info:
        Settings(_env_file=None, APP_ENV="production", ENVIRONMENT="production")
    msg = str(exc_info.value)
    assert "SECRET_KEY" in msg
    assert "JWT_SECRET_KEY" in msg
    assert "INITIAL_ADMIN_PASSWORD" in msg
    assert "Admin@1234" not in msg
    assert "change-me-in-production-super-secret-key" not in msg
    assert "jwt-super-secret-key-change-me" not in msg

    # Production with empty/missing secrets rejected via ENVIRONMENT alias too
    with pytest.raises(ValueError) as exc_empty:
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            SECRET_KEY="",
            JWT_SECRET_KEY="short",
            INITIAL_ADMIN_PASSWORD="",
        )
    assert "SECRET_KEY" in str(exc_empty.value)
    assert "JWT_SECRET_KEY" in str(exc_empty.value)
    assert "INITIAL_ADMIN_PASSWORD" in str(exc_empty.value)
    assert "short" not in str(exc_empty.value)

    # Production with strong non-default secrets passes
    prod_ok = Settings(
        _env_file=None,
        APP_ENV="production",
        ENVIRONMENT="production",
        SECRET_KEY="s" * 40 + "-unique-prod-secret",
        JWT_SECRET_KEY="j" * 40 + "-unique-jwt-secret",
        INITIAL_ADMIN_PASSWORD="StrongProdPassword!987",
    )
    assert prod_ok.is_production is True


# ── P1-B: Officer Assignment Account Status Validation ───────────────────────


@pytest.mark.asyncio
async def test_assign_case_rejects_inactive_and_missing_officers(client, db_session):
    """assign_case accepts ACTIVE officer, rejects SUSPENDED/DEACTIVATED/DELETED (422), and missing (404)."""
    finder = User(
        email="p2a_finder@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Finder",
        last_name="P2",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    claimant = User(
        email="p2a_claimant@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Claimant",
        last_name="P2",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    admin = User(
        email="p2a_admin@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Admin",
        last_name="P2",
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    off_active = User(
        email="p2a_off_act@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Active",
        last_name="Off",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    off_susp = User(
        email="p2a_off_susp@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Susp",
        last_name="Off",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.SUSPENDED,
        email_verified=True,
    )
    off_deact = User(
        email="p2a_off_deact@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Deact",
        last_name="Off",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.DEACTIVATED,
        email_verified=True,
    )
    off_del = User(
        email="p2a_off_del@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Del",
        last_name="Off",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.DELETED,
        email_verified=True,
    )
    cat = Category(name="Keys", slug="keys", icon="Key")
    db_session.add_all([finder, claimant, admin, off_active, off_susp, off_deact, off_del, cat])
    await db_session.commit()
    for obj in (finder, claimant, admin, off_active, off_susp, off_deact, off_del, cat):
        await db_session.refresh(obj)

    h_admin = {"Authorization": f"Bearer {create_access_token(subject=str(admin.id))}"}
    h_claimant = {"Authorization": f"Bearer {create_access_token(subject=str(claimant.id))}"}

    lost = Report(
        user_id=claimant.id,
        category_id=cat.id,
        type=ReportType.LOST,
        item_name="Bike Keys",
        description="Lost keys",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
        status=ReportStatus.ACTIVE,
    )
    found = Report(
        user_id=finder.id,
        category_id=cat.id,
        type=ReportType.FOUND,
        item_name="Bike Keys",
        description="Found keys",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
        status=ReportStatus.ACTIVE,
    )
    db_session.add_all([lost, found])
    await db_session.commit()
    await db_session.refresh(lost)
    await db_session.refresh(found)

    claim_id = (
        await client.post(
            "/api/v1/claims/",
            headers=h_claimant,
            json={"lost_report_id": str(lost.id), "found_report_id": str(found.id)},
        )
    ).json()["id"]

    # Missing officer returns 404
    missing_res = await client.post(
        "/api/v1/officer/assign",
        headers=h_admin,
        json={"officer_id": str(uuid.uuid4()), "claim_id": claim_id},
    )
    assert missing_res.status_code == 404

    # Inactive statuses rejected with 422
    for bad_off in (off_susp, off_deact, off_del):
        res = await client.post(
            "/api/v1/officer/assign",
            headers=h_admin,
            json={"officer_id": str(bad_off.id), "claim_id": claim_id},
        )
        assert res.status_code == 422, f"Expected 422 for {bad_off.status}, got {res.status_code}"

    # ACTIVE officer succeeds
    ok_res = await client.post(
        "/api/v1/officer/assign",
        headers=h_admin,
        json={"officer_id": str(off_active.id), "claim_id": claim_id},
    )
    assert ok_res.status_code == 201

    # P3-1: assigned_officer_id redacted for claimant, visible for admin
    c_view = (await client.get(f"/api/v1/claims/{claim_id}", headers=h_claimant)).json()
    assert c_view["assigned_officer_id"] is None
    a_view = (await client.get(f"/api/v1/claims/{claim_id}", headers=h_admin)).json()
    assert a_view["assigned_officer_id"] == str(off_active.id)


# ── P2-D & P2-E: Category Validation and External Evidence URL Scheme Checks ─


@pytest.mark.asyncio
async def test_unknown_category_rejected_and_evidence_url_schemes_validated(client, db_session):
    """Unknown category UUID fails (no fallback/auto-create); external evidence URLs allow HTTPS only."""
    user = User(
        email="p2de_user@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Owner",
        last_name="DE",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    finder = User(
        email="p2de_finder@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Finder",
        last_name="DE",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat = Category(name="Electronics", slug="electronics", icon="Smartphone")
    db_session.add_all([user, finder, cat])
    await db_session.commit()
    for obj in (user, finder, cat):
        await db_session.refresh(obj)

    h_user = {"Authorization": f"Bearer {create_access_token(subject=str(user.id))}"}
    h_finder = {"Authorization": f"Bearer {create_access_token(subject=str(finder.id))}"}

    # Unknown category UUID rejected cleanly without creating "General"
    bad_cat_res = await client.post(
        "/api/v1/reports/",
        headers=h_user,
        json={
            "type": "lost",
            "category_id": str(uuid.uuid4()),
            "item_name": "Unknown Cat Item",
            "description": "Should fail category check",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": date.today().isoformat(),
        },
    )
    assert bad_cat_res.status_code == 422
    cat_count = await db_session.scalar(select(func.count(Category.id)))
    assert cat_count == 1

    # Valid category succeeds
    lost_id = (
        await client.post(
            "/api/v1/reports/",
            headers=h_user,
            json={
                "type": "lost",
                "category_id": str(cat.id),
                "item_name": "Valid Phone",
                "description": "Lost phone",
                "state": "Telangana",
                "district": "Hyderabad",
                "event_date": date.today().isoformat(),
            },
        )
    ).json()["id"]
    found_id = (
        await client.post(
            "/api/v1/reports/",
            headers=h_finder,
            json={
                "type": "found",
                "category_id": str(cat.id),
                "item_name": "Valid Phone",
                "description": "Found phone",
                "state": "Telangana",
                "district": "Hyderabad",
                "event_date": date.today().isoformat(),
            },
        )
    ).json()["id"]

    # Unsafe external evidence URL schemes rejected (422)
    for unsafe_url in (
        "javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "file:///etc/passwd",
        "http://insecure.example.com/receipt.pdf",
        "ftp://files.example.com/receipt.pdf",
        "not-a-valid-url",
    ):
        res = await client.post(
            "/api/v1/claims/",
            headers=h_user,
            json={
                "lost_report_id": lost_id,
                "found_report_id": found_id,
                "evidence": [{"evidence_type": "receipt", "file_url": unsafe_url}],
            },
        )
        assert res.status_code == 422, f"Expected 422 for {unsafe_url}, got {res.status_code}"

    # Valid HTTPS external evidence URL succeeds
    ok_res = await client.post(
        "/api/v1/claims/",
        headers=h_user,
        json={
            "lost_report_id": lost_id,
            "found_report_id": found_id,
            "evidence": [{"evidence_type": "receipt", "file_url": "https://docs.example.com/receipt.pdf"}],
        },
    )
    assert ok_res.status_code == 201
    assert ok_res.json()["evidence"][0]["file_url"] == "https://docs.example.com/receipt.pdf"


# ── P2-A: Evidence Cleanup on Partial/DB Failures ────────────────────────────


@pytest.mark.asyncio
async def test_claim_and_additional_evidence_cleanup_on_upload_or_commit_failure(client, db_session):
    """Saved files are deleted on partial upload or commit failure; pre-existing evidence stays intact."""
    finder = User(
        email="p2cl_finder@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Finder",
        last_name="CL",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    claimant = User(
        email="p2cl_claimant@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Claimant",
        last_name="CL",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    officer = User(
        email="p2cl_officer@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Officer",
        last_name="CL",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat = Category(name="Bags", slug="bags-luggage", icon="Briefcase")
    db_session.add_all([finder, claimant, officer, cat])
    await db_session.commit()
    for obj in (finder, claimant, officer, cat):
        await db_session.refresh(obj)

    h_claimant = {"Authorization": f"Bearer {create_access_token(subject=str(claimant.id))}"}
    h_officer = {"Authorization": f"Bearer {create_access_token(subject=str(officer.id))}"}

    lost = Report(
        user_id=claimant.id,
        category_id=cat.id,
        type=ReportType.LOST,
        item_name="Tote Bag",
        description="Lost tote",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
        status=ReportStatus.ACTIVE,
    )
    found = Report(
        user_id=finder.id,
        category_id=cat.id,
        type=ReportType.FOUND,
        item_name="Tote Bag",
        description="Found tote",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
        status=ReportStatus.ACTIVE,
    )
    db_session.add_all([lost, found])
    await db_session.commit()
    await db_session.refresh(lost)
    await db_session.refresh(found)
    lost_id, found_id = str(lost.id), str(found.id)

    base_dir = Path(StorageService.get_private_evidence_base_dir()).resolve()
    real_save = StorageService.save_private_evidence

    # 1. First file upload fails cleanly (no orphan file, no claim created)
    with patch.object(StorageService, "save_private_evidence", side_effect=RuntimeError("disk full")):
        with pytest.raises(RuntimeError, match="disk full"):
            await client.post(
                "/api/v1/claims/submit-with-evidence",
                headers=h_claimant,
                data={"lost_report_id": lost_id, "found_report_id": found_id, "ownership_clues": "red tag"},
                files=[("files", ("first.pdf", _pdf_bytes("first"), "application/pdf"))],
            )
    assert (await db_session.scalar(select(func.count(Claim.id)))) == 0

    # 2. Second file fails after first succeeds -> first file deleted & rolled back
    partial_paths: list[str] = []

    def _fail_second(b, fn, c_id, ev_id):
        if len(partial_paths) == 1:
            raise RuntimeError("second upload failed")
        st = real_save(b, fn, c_id, ev_id)
        partial_paths.append(st["file_path"])
        return st

    with patch.object(StorageService, "save_private_evidence", side_effect=_fail_second):
        with pytest.raises(RuntimeError, match="second upload failed"):
            await client.post(
                "/api/v1/claims/submit-with-evidence",
                headers=h_claimant,
                data={"lost_report_id": lost_id, "found_report_id": found_id, "ownership_clues": "red tag"},
                files=[
                    ("files", ("p1.pdf", _pdf_bytes("p1"), "application/pdf")),
                    ("files", ("p2.pdf", _pdf_bytes("p2"), "application/pdf")),
                ],
            )
    assert len(partial_paths) == 1
    assert not (base_dir / partial_paths[0]).exists()
    assert (await db_session.scalar(select(func.count(Claim.id)))) == 0

    # 3. DB commit failure after upload cleans up newly uploaded file
    commit_fail_paths: list[str] = []

    def _track_save(b, fn, c_id, ev_id):
        st = real_save(b, fn, c_id, ev_id)
        commit_fail_paths.append(st["file_path"])
        return st

    with patch.object(StorageService, "save_private_evidence", side_effect=_track_save):
        with patch.object(db_session, "commit", new=AsyncMock(side_effect=RuntimeError("db commit error"))):
            with pytest.raises(RuntimeError, match="db commit error"):
                await client.post(
                    "/api/v1/claims/submit-with-evidence",
                    headers=h_claimant,
                    data={"lost_report_id": lost_id, "found_report_id": found_id, "ownership_clues": "red tag"},
                    files=[("files", ("cf.pdf", _pdf_bytes("cf"), "application/pdf"))],
                )
    assert len(commit_fail_paths) == 1
    assert not (base_dir / commit_fail_paths[0]).exists()

    # 4. Successful initial claim with file -> then request more evidence
    ok_res = await client.post(
        "/api/v1/claims/submit-with-evidence",
        headers=h_claimant,
        data={"lost_report_id": lost_id, "found_report_id": found_id, "ownership_clues": "red tag"},
        files=[("files", ("initial.pdf", _pdf_bytes("initial"), "application/pdf"))],
    )
    assert ok_res.status_code == 201
    claim_id = ok_res.json()["id"]
    initial_ev_id = uuid.UUID(ok_res.json()["evidence"][0]["id"])
    initial_ev_db = (
        await db_session.execute(select(ClaimEvidence).where(ClaimEvidence.id == initial_ev_id))
    ).scalar_one()
    initial_path = base_dir / initial_ev_db.file_path
    assert initial_path.exists()

    req_more = await client.patch(
        f"/api/v1/claims/{claim_id}/review",
        headers=h_officer,
        json={"status": "more_evidence_required", "officer_notes": "Upload clearer photo"},
    )
    assert req_more.status_code == 200

    # 5. Additional evidence 2nd file fails -> new file deleted, pre-existing initial file UNTOUCHED
    extra_paths: list[str] = []

    def _fail_second_extra(b, fn, c_id, ev_id):
        if len(extra_paths) == 1:
            raise RuntimeError("extra upload failed")
        st = real_save(b, fn, c_id, ev_id)
        extra_paths.append(st["file_path"])
        return st

    with patch.object(StorageService, "save_private_evidence", side_effect=_fail_second_extra):
        with pytest.raises(RuntimeError, match="extra upload failed"):
            await client.post(
                f"/api/v1/claims/{claim_id}/evidence",
                headers=h_claimant,
                data={"evidence_type": "supporting_document", "description": "More proof"},
                files=[
                    ("files", ("e1.pdf", _pdf_bytes("e1"), "application/pdf")),
                    ("files", ("e2.pdf", _pdf_bytes("e2"), "application/pdf")),
                ],
            )
    assert len(extra_paths) == 1
    assert not (base_dir / extra_paths[0]).exists()
    assert initial_path.exists()


# ── P2-B: list_user_claims() Unassigned Appeal Visibility & Recusal ──────────


@pytest.mark.asyncio
async def test_list_user_claims_includes_eligible_unassigned_appeals_with_recusal(client, db_session):
    """SECURITY_OFFICER sees assigned appeals and eligible unassigned appeals, never private data on recused/other appeals."""
    finder = User(
        email="p2b_finder@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="F",
        last_name="B",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    c1 = User(
        email="p2b_c1@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="C1",
        last_name="B",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    c2 = User(
        email="p2b_c2@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="C2",
        last_name="B",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    off_orig = User(
        email="p2b_orig@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Orig",
        last_name="Off",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    off_elig = User(
        email="p2b_elig@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Elig",
        last_name="Off",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    off_other = User(
        email="p2b_other@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Other",
        last_name="Off",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat = Category(name="Wallets", slug="wallets-money", icon="Wallet")
    db_session.add_all([finder, c1, c2, off_orig, off_elig, off_other, cat])
    await db_session.commit()
    for obj in (finder, c1, c2, off_orig, off_elig, off_other, cat):
        await db_session.refresh(obj)

    found = Report(
        user_id=finder.id,
        category_id=cat.id,
        type=ReportType.FOUND,
        item_name="Brown Wallet",
        description="Found wallet",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
        status=ReportStatus.ACTIVE,
    )
    l1 = Report(
        user_id=c1.id,
        category_id=cat.id,
        type=ReportType.LOST,
        item_name="Wallet 1",
        description="Lost 1",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
        status=ReportStatus.ACTIVE,
    )
    l2 = Report(
        user_id=c2.id,
        category_id=cat.id,
        type=ReportType.LOST,
        item_name="Wallet 2",
        description="Lost 2",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
        status=ReportStatus.ACTIVE,
    )
    db_session.add_all([found, l1, l2])
    await db_session.commit()
    for r in (found, l1, l2):
        await db_session.refresh(r)

    # Claim 1: unassigned active appeal originally rejected by off_orig
    claim_unassigned = Claim(
        lost_report_id=l1.id,
        found_report_id=found.id,
        claimant_id=c1.id,
        status=ClaimStatus.APPEALED,
        assigned_officer_id=off_orig.id,
        rejection_reason="Blurry photo",
    )
    # Claim 2: active appeal assigned specifically to off_elig
    claim_assigned = Claim(
        lost_report_id=l2.id,
        found_report_id=found.id,
        claimant_id=c2.id,
        status=ClaimStatus.APPEALED,
        assigned_officer_id=off_orig.id,
        rejection_reason="Missing card detail",
    )
    db_session.add_all([claim_unassigned, claim_assigned])
    await db_session.flush()

    db_session.add_all([
        ClaimAppeal(
            claim_id=claim_unassigned.id,
            appellant_id=c1.id,
            status=AppealStatus.SUBMITTED,
            appeal_reason="Uploading better photo",
            original_reviewer_id=off_orig.id,
            original_rejection_reason="Blurry photo",
        ),
        ClaimAppeal(
            claim_id=claim_assigned.id,
            appellant_id=c2.id,
            status=AppealStatus.UNDER_REVIEW,
            appeal_reason="Adding bank card proof",
            original_reviewer_id=off_orig.id,
            assigned_reviewer_id=off_elig.id,
            original_rejection_reason="Missing card detail",
        ),
    ])
    await db_session.commit()

    h_elig = {"Authorization": f"Bearer {create_access_token(subject=str(off_elig.id))}"}
    h_other = {"Authorization": f"Bearer {create_access_token(subject=str(off_other.id))}"}
    h_orig = {"Authorization": f"Bearer {create_access_token(subject=str(off_orig.id))}"}

    # Eligible officer sees BOTH the assigned appeal and the eligible unassigned appeal
    elig_items = (await client.get("/api/v1/claims/?all=true", headers=h_elig)).json()["items"]
    elig_ids = {i["id"] for i in elig_items}
    assert str(claim_unassigned.id) in elig_ids
    assert str(claim_assigned.id) in elig_ids

    # Unrelated officer sees the unassigned appeal pool item, NOT the one assigned to off_elig
    other_items = (await client.get("/api/v1/claims/?all=true", headers=h_other)).json()["items"]
    other_ids = {i["id"] for i in other_items}
    assert str(claim_unassigned.id) in other_ids
    assert str(claim_assigned.id) not in other_ids

    # Recused original reviewer gets appeal details redacted (original_reviewer_id None)
    orig_items = (await client.get("/api/v1/claims/?all=true", headers=h_orig)).json()["items"]
    for item in orig_items:
        assert item["appeals"][0]["original_reviewer_id"] is None
        assert item["admin_notes"] is None


# ── P2-C: Alembic Explicit Local URL Override ────────────────────────────────


def test_alembic_env_respects_explicit_local_url_override(tmp_path: Path):
    """Running Alembic with an explicit local sqlite+aiosqlite URL targets that file, never production."""
    import sqlite3
    from alembic import command
    from alembic.config import Config

    db_file = tmp_path / "alembic_override.db"
    local_url = f"sqlite+aiosqlite:///{db_file.as_posix()}"

    # Seed minimal baseline tables so 20261222_01, 20261222_02, 20261225_01, and 20261227_01 run cleanly
    con = sqlite3.connect(str(db_file))
    con.execute("CREATE TABLE users (id TEXT PRIMARY KEY)")
    con.execute(
        "CREATE TABLE categories (id TEXT PRIMARY KEY, name TEXT NOT NULL, slug TEXT UNIQUE NOT NULL, icon TEXT, parent_id TEXT, is_active INTEGER NOT NULL, display_order INTEGER NOT NULL)"
    )
    con.execute(
        "INSERT INTO categories (id, name, slug, icon, parent_id, is_active, display_order) VALUES (?, ?, ?, ?, NULL, 1, 0)",
        ("30e56d1dc7ac4474b5b19f76977bb1d2", "General", "general", "Package"),
    )
    con.execute("CREATE TABLE reports (id TEXT PRIMARY KEY, status TEXT, category_id TEXT, subcategory_id TEXT)")
    con.execute("CREATE TABLE claims (id TEXT PRIMARY KEY, status TEXT)")
    con.execute(
        "CREATE TABLE verification_questions (id TEXT PRIMARY KEY, report_id TEXT, question_text TEXT, display_order INTEGER)"
    )
    con.execute(
        "CREATE TABLE audit_logs (id TEXT PRIMARY KEY, user_id TEXT, action TEXT, resource_type TEXT, resource_id TEXT, old_values TEXT, new_values TEXT, ip_address TEXT, user_agent TEXT, reason TEXT, created_at TEXT)"
    )
    con.commit()
    con.close()

    backend_dir = Path(__file__).resolve().parent.parent
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", local_url)

    command.upgrade(cfg, "head")

    con = sqlite3.connect(str(db_file))
    version = con.execute("SELECT version_num FROM alembic_version").fetchone()[0]
    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    vq_cols = {r[1] for r in con.execute("PRAGMA table_info('verification_questions')").fetchall()}
    vq_idx = {r[1] for r in con.execute("PRAGMA index_list('verification_questions')").fetchall()}
    ca_idx = {r[1] for r in con.execute("PRAGMA index_list('claim_appeals')").fetchall()}
    user_cols = {r[1] for r in con.execute("PRAGMA table_info('users')").fetchall()}
    audit_cols = {r[1] for r in con.execute("PRAGMA table_info('audit_logs')").fetchall()}
    cat_slugs = {r[0] for r in con.execute("SELECT slug FROM categories").fetchall()}
    con.close()

    assert version == "20261227_01_seed_cats"
    assert len(version) <= 32
    assert "claim_appeals" in tables
    assert "deleted_records" in tables
    assert {"is_active", "source_template_key"}.issubset(vq_cols)
    assert {"token_version", "deleted_at"}.issubset(user_cols)
    assert {"actor_email", "actor_name", "actor_role", "entity_label", "outcome", "request_id", "prev_hash", "entry_hash"}.issubset(audit_cols)
    assert "uq_verification_questions_report_template" in vq_idx
    assert "uq_claim_active_appeal" in ca_idx
    assert "general" in cat_slugs
    assert "wallets-money" in cat_slugs
    assert len(cat_slugs) == 11

    command.downgrade(cfg, "20261225_01_admin_control")
    con = sqlite3.connect(str(db_file))
    cat_slugs_after_seed_down = {r[0] for r in con.execute("SELECT slug FROM categories").fetchall()}
    con.close()
    assert cat_slugs_after_seed_down == {"general"}

    command.downgrade(cfg, "20261222_02_verify_improve")
    con = sqlite3.connect(str(db_file))
    tables_mid = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    con.close()
    assert "deleted_records" not in tables_mid
    assert "claim_appeals" in tables_mid

    command.downgrade(cfg, "20261222_01_reporter_phone")
    con = sqlite3.connect(str(db_file))
    tables_after = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    con.close()
    assert "claim_appeals" not in tables_after

    command.upgrade(cfg, "head")


def test_alembic_postgres_url_conversion_and_keepalive_tuning():
    """Verify PostgreSQL asyncpg URLs convert safely to psycopg2 preserving host/TLS without touching SQLite."""
    import ast
    from sqlalchemy.engine import make_url

    env_path = Path(__file__).resolve().parent.parent / "alembic" / "env.py"
    source = env_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(env_path))
    helper_names = {
        "_LOCAL_HOSTS",
        "_ASYNC_SSL_TO_SSLMODE",
        "_is_postgres_url",
        "_to_sync_postgres_url",
        "_postgres_connect_args",
    }
    ns = {"make_url": make_url}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in helper_names:
            exec(compile(ast.Module(body=[node], type_ignores=[]), str(env_path), "exec"), ns)
        elif isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id in helper_names for t in node.targets
        ):
            exec(compile(ast.Module(body=[node], type_ignores=[]), str(env_path), "exec"), ns)

    is_pg = ns["_is_postgres_url"]
    to_sync = ns["_to_sync_postgres_url"]
    connect_args = ns["_postgres_connect_args"]()

    # Remote asyncpg URL without query params -> psycopg2 + original host + sslmode=require
    remote = to_sync("postgresql+asyncpg://u:p%40ss@db.example.render.com:5432/findnest_db")
    parsed_remote = make_url(remote)
    assert parsed_remote.drivername == "postgresql+psycopg2"
    assert parsed_remote.host == "db.example.render.com"
    assert parsed_remote.port == 5432
    assert parsed_remote.database == "findnest_db"
    assert parsed_remote.username == "u"
    assert parsed_remote.password == "p@ss"
    assert parsed_remote.query["sslmode"] == "require"
    assert "ssl" not in parsed_remote.query

    # asyncpg ssl=require translated cleanly to sslmode=require
    with_ssl = make_url(to_sync("postgresql+asyncpg://u:p@db.example.render.com/db?ssl=require"))
    assert with_ssl.drivername == "postgresql+psycopg2"
    assert with_ssl.query["sslmode"] == "require"
    assert "ssl" not in with_ssl.query

    # Explicit sslmode preserved (verify-full)
    with_verify = make_url(
        to_sync("postgresql+asyncpg://u:p@db.example.render.com/db?sslmode=verify-full&application_name=alembic")
    )
    assert with_verify.query["sslmode"] == "verify-full"
    assert with_verify.query["application_name"] == "alembic"

    # Local PostgreSQL converted to psycopg2 without forcing sslmode=require
    local_pg = make_url(to_sync("postgresql+asyncpg://u:p@localhost:5432/localdb"))
    assert local_pg.drivername == "postgresql+psycopg2"
    assert "sslmode" not in local_pg.query

    # SQLite URL left completely untouched
    sqlite_url = "sqlite+aiosqlite:///C:/tmp/test.db"
    assert is_pg(sqlite_url) is False
    assert to_sync(sqlite_url) == sqlite_url

    # Timeout and TCP keepalives configured
    assert connect_args["connect_timeout"] == 30
    assert connect_args["keepalives"] == 1
    assert connect_args["keepalives_idle"] == 30
    assert connect_args["keepalives_interval"] == 10
    assert connect_args["keepalives_count"] == 5
