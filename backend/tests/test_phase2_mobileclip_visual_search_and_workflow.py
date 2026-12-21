"""
FindNest Phase 2 Tests: MobileCLIP-S0 ONNX Embeddings, Migration, Visual Search,
Real-Image Discrimination, Concurrency/Transaction Safety, and Complete Match Lifecycle.
"""

import asyncio
from datetime import date
from decimal import Decimal
import io
import logging
from pathlib import Path
from unittest.mock import MagicMock, AsyncMock, patch
import uuid

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance
import pytest
import pytest_asyncio
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.exceptions import ValidationError
from app.core.security import create_access_token, hash_password
from app.models.category import Category
from app.models.handover import HandoverMethod, HandoverRecord, HandoverStatus
from app.models.match import AIMatch, ImageEmbedding, MatchStatus
from app.models.notification import Notification
from app.models.report import PrivateItemDetail, Report, ReportPhotograph, ReportStatus, ReportType
from app.models.claim import Claim, ClaimStatus
from app.models.user import AccountStatus, User, UserRole
from app.services.admin_service import AdminService
from app.services.handover_service import HandoverService
from app.services.match_service import MatchService
from app.services.storage_service import StorageService
from app.services.visual_embedding_service import VisualEmbeddingService
from app.schemas.handover import HandoverConfirmRequest

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def _load_fixture_bytes(name: str) -> bytes:
    return (FIXTURES_DIR / name).read_bytes()


def _draw_watch_scene(bg_color=(230, 225, 215), strap_color=(35, 35, 45), dial_color=(20, 90, 140)) -> Image.Image:
    """Create a distinct wristwatch-like object image for structural UI/API flow tests."""
    img = Image.new("RGB", (280, 280), bg_color)
    draw = ImageDraw.Draw(img)
    draw.rectangle([112, 20, 168, 260], fill=strap_color)
    draw.ellipse([78, 78, 202, 202], fill=(200, 205, 210), outline=(60, 60, 65), width=4)
    draw.ellipse([90, 90, 190, 190], fill=dial_color)
    draw.line([140, 140, 140, 102], fill=(245, 245, 245), width=4)
    draw.line([140, 140, 172, 140], fill=(235, 200, 90), width=3)
    return img


def _to_jpeg_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


@pytest_asyncio.fixture
async def phase2_actors(db_session):
    """Create verified users (owner, finder, stranger, officer) and two distinct categories."""
    owner = User(
        email="p2owner@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Asha",
        last_name="Rao",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    finder = User(
        email="p2finder@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Vikram",
        last_name="Nair",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    stranger = User(
        email="p2stranger@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Kiran",
        last_name="Patel",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    admin = User(
        email="p2admin@findnest.in",
        password_hash=hash_password("Pass123!"),
        first_name="Admin",
        last_name="Lead",
        role=UserRole.SUPER_ADMIN,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    cat_watches = Category(name="Watches", slug="watches", icon="Watch")
    cat_bags = Category(name="Bags", slug="bags", icon="Briefcase")
    db_session.add_all([owner, finder, stranger, admin, cat_watches, cat_bags])
    await db_session.commit()
    for obj in (owner, finder, stranger, admin, cat_watches, cat_bags):
        await db_session.refresh(obj)

    return {
        "owner": owner,
        "finder": finder,
        "stranger": stranger,
        "admin": admin,
        "token_owner": create_access_token(subject=str(owner.id)),
        "token_finder": create_access_token(subject=str(finder.id)),
        "token_stranger": create_access_token(subject=str(stranger.id)),
        "cat_watches": cat_watches,
        "cat_bags": cat_bags,
    }


@pytest.mark.asyncio
async def test_real_images_mobileclip_similarity_and_preprocess_validation():
    """Verify real CC photographs separate same-object angles from same-category and unrelated distractors."""
    with Image.open(FIXTURES_DIR / "casio_0.jpg") as im_c0, \
         Image.open(FIXTURES_DIR / "casio_1.jpg") as im_c1, \
         Image.open(FIXTURES_DIR / "nalgene_a1.jpg") as im_n1, \
         Image.open(FIXTURES_DIR / "nalgene_blue.jpg") as im_nb, \
         Image.open(FIXTURES_DIR / "keys_0.jpg") as im_k0:
        emb_c0 = VisualEmbeddingService.extract_visual_features(im_c0)
        emb_c1 = VisualEmbeddingService.extract_visual_features(im_c1)
        emb_c0_dark = VisualEmbeddingService.extract_visual_features(
            ImageEnhance.Brightness(im_c0).enhance(0.50)
        )
        emb_n1 = VisualEmbeddingService.extract_visual_features(im_n1)
        emb_nb = VisualEmbeddingService.extract_visual_features(im_nb)
        emb_k0 = VisualEmbeddingService.extract_visual_features(im_k0)

    for emb in (emb_c0, emb_c1, emb_c0_dark, emb_n1, emb_nb, emb_k0):
        assert emb.shape == (512,)
        assert abs(float(np.linalg.norm(emb)) - 1.0) < 1e-4

    same_angle = VisualEmbeddingService.calibrate_similarity(float(np.dot(emb_c0, emb_c1)))
    same_dark = VisualEmbeddingService.calibrate_similarity(float(np.dot(emb_c0, emb_c0_dark)))
    same_cat_diff = VisualEmbeddingService.calibrate_similarity(float(np.dot(emb_n1, emb_nb)))
    unrelated_watch_bldg = VisualEmbeddingService.calibrate_similarity(float(np.dot(emb_c0, emb_k0)))

    assert same_angle > 0.85
    assert same_dark > 0.85
    assert same_angle > same_cat_diff
    assert unrelated_watch_bldg == 0.0

    # Strict validation rejects unsupported preprocessing configs
    with pytest.raises(RuntimeError):
        VisualEmbeddingService._validate_preprocess_config(
            {"embed_dim": 768, "preprocessing": {"color_mode": "RGB", "interpolation": "bilinear", "resize_short_edge": 256, "center_crop": [256, 256]}}
        )
    with pytest.raises(RuntimeError):
        VisualEmbeddingService._validate_preprocess_config(
            {"embed_dim": 512, "preprocessing": {"color_mode": "BGR", "interpolation": "bilinear", "resize_short_edge": 256, "center_crop": [256, 256]}}
        )


def test_multi_event_loop_async_inference():
    """Verify VisualEmbeddingService.extract_visual_features_async works safely across distinct event loops."""
    VisualEmbeddingService.reset_session()
    img = _draw_watch_scene()

    async def _run_once():
        return await VisualEmbeddingService.extract_visual_features_async(img)

    emb1 = asyncio.run(_run_once())
    emb2 = asyncio.run(_run_once())
    assert emb1 is not None and emb2 is not None
    assert float(np.dot(emb1, emb2)) > 0.9999

    VisualEmbeddingService.reset_session()
    emb3 = asyncio.run(_run_once())
    assert emb3 is not None
    assert float(np.dot(emb1, emb3)) > 0.9999


@pytest.mark.asyncio
async def test_legacy_migration_and_concurrent_savepoint_safety(db_session, phase2_actors):
    """Verify legacy migration updates in place and IntegrityError savepoint rollback never poisons outer session."""
    owner = phase2_actors["owner"]
    cat = phase2_actors["cat_watches"]

    report = Report(
        user_id=owner.id,
        category_id=cat.id,
        type=ReportType.LOST,
        item_name="Casio Watch",
        description="Digital wristwatch lost near metro gate",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
        status=ReportStatus.ACTIVE,
    )
    db_session.add(report)
    await db_session.commit()
    await db_session.refresh(report)

    photo_id = uuid.uuid4()
    meta = StorageService.save_report_photo(_load_fixture_bytes("casio_0.jpg"), "watch.jpg", report.id, photo_id)
    photo = ReportPhotograph(
        id=photo_id,
        report_id=report.id,
        file_path=meta["file_path"],
        file_url=meta["file_url"],
        thumbnail_url=meta["thumbnail_url"],
        order=0,
        is_primary=True,
        content_type=meta["content_type"],
        file_size=meta["file_size"],
    )
    db_session.add(photo)
    await db_session.flush()

    legacy_vec = np.ones(512, dtype=np.float32) / np.sqrt(512.0)
    db_session.add(
        ImageEmbedding(
            photograph_id=photo.id,
            embedding_data=legacy_vec.tobytes(),
            model_name="clip-vit-b-32",
            dimensions=512,
        )
    )
    await db_session.commit()

    migrated = await VisualEmbeddingService.get_or_create_photo_embedding(db_session, photo)
    await db_session.commit()
    assert migrated is not None
    assert not np.allclose(migrated, legacy_vec)

    # Simulate concurrent IntegrityError during another photo's insert inside savepoint
    photo2_id = uuid.uuid4()
    meta2 = StorageService.save_report_photo(_load_fixture_bytes("casio_1.jpg"), "watch2.jpg", report.id, photo2_id)
    photo2 = ReportPhotograph(
        id=photo2_id,
        report_id=report.id,
        file_path=meta2["file_path"],
        file_url=meta2["file_url"],
        thumbnail_url=meta2["thumbnail_url"],
        order=1,
        is_primary=False,
        content_type=meta2["content_type"],
        file_size=meta2["file_size"],
    )
    db_session.add(photo2)
    await db_session.commit()

    orig_flush = db_session.flush
    call_count = 0

    async def _flaky_flush(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            raise IntegrityError("INSERT", {}, Exception("UNIQUE constraint failed"))
        return await orig_flush(*args, **kwargs)

    with patch.object(db_session, "flush", side_effect=_flaky_flush):
        emb2 = await VisualEmbeddingService.get_or_create_photo_embedding(db_session, photo2)
    assert emb2 is not None
    # Outer session must still be completely usable and committable!
    report.city = "Madhapur"
    await db_session.commit()
    await db_session.refresh(report)
    assert report.city == "Madhapur"

    # Reset photo2 back to legacy and verify offline CLI backfill migrates it cleanly
    db_session.add(
        ImageEmbedding(
            photograph_id=photo2.id,
            embedding_data=legacy_vec.tobytes(),
            model_name="old-handcrafted",
            dimensions=512,
        )
    )
    await db_session.commit()
    stats = await VisualEmbeddingService.backfill_incompatible_embeddings(db_session, batch_size=10)
    assert stats["scanned"] == 1
    assert stats["migrated"] == 1
    assert stats["failed"] == 0


@pytest.mark.asyncio
async def test_visual_search_preserves_private_details_filters_unrelated_and_caps_migration(
    client, db_session, phase2_actors
):
    """Verify PrivateItemDetail survives visual search, default threshold rejects unrelated real photos, and lazy migration is bounded."""
    headers_owner = {"Authorization": f"Bearer {phase2_actors['token_owner']}"}
    headers_finder = {"Authorization": f"Bearer {phase2_actors['token_finder']}"}

    # Report 1: Casio Watch with confidential verification clues
    r_watch = await client.post(
        "/api/v1/reports/",
        json={
            "type": "found",
            "category_id": str(phase2_actors["cat_watches"].id),
            "item_name": "Casio F-91W Watch",
            "description": "Black digital watch found near platform 2",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
            "private_details": {
                "unique_marks": "Engraved initials AR on backplate",
                "hidden_characteristics": "Scratched clasp pin",
            },
        },
        headers=headers_finder,
    )
    watch_id = r_watch.json()["id"]
    await client.post(
        f"/api/v1/reports/{watch_id}/photos",
        files=[("files", ("casio.jpg", _load_fixture_bytes("casio_0.jpg"), "image/jpeg"))],
        headers=headers_finder,
    )

    # Search using angled real photo casio_1.jpg -> ranks #1, private_details stripped from response
    search_res = await client.post(
        "/api/v1/search/visual",
        files=[("file", ("query_casio.jpg", _load_fixture_bytes("casio_1.jpg"), "image/jpeg"))],
    )
    assert search_res.status_code == 200
    data = search_res.json()
    assert data["total"] == 1
    assert data["items"][0]["id"] == watch_id
    assert data["items"][0]["similarity_score"] >= 0.85
    assert data["items"][0]["private_details"] is None

    # CRITICAL REGRESSION CHECK: PrivateItemDetail row MUST still exist in DB!
    priv_res = await db_session.execute(
        select(PrivateItemDetail).where(PrivateItemDetail.report_id == uuid.UUID(watch_id))
    )
    priv_row = priv_res.scalar_one_or_none()
    assert priv_row is not None
    assert priv_row.unique_marks == "Engraved initials AR on backplate"

    # Unrelated real photo (keys_0.jpg building) against Casio watch at DEFAULT threshold (0.25) -> 0 results!
    unrelated_res = await client.post(
        "/api/v1/search/visual",
        files=[("file", ("building.jpg", _load_fixture_bytes("keys_0.jpg"), "image/jpeg"))],
    )
    assert unrelated_res.status_code == 200
    assert unrelated_res.json()["total"] == 0
    assert unrelated_res.json()["items"] == []

    # Bounded lazy migration per request: invalidate embedding and set limit=0 -> skipped cleanly without inline compute
    await db_session.execute(
        select(ImageEmbedding)
    )
    emb_rec = (
        await db_session.execute(
            select(ImageEmbedding).join(ReportPhotograph).where(ReportPhotograph.report_id == uuid.UUID(watch_id))
        )
    ).scalar_one()
    emb_rec.model_name = "legacy-handcrafted"
    await db_session.commit()

    with patch.object(settings, "VISUAL_LAZY_MIGRATION_LIMIT_PER_REQUEST", 0):
        bounded_res = await client.post(
            "/api/v1/search/visual",
            files=[("file", ("query_casio.jpg", _load_fixture_bytes("casio_1.jpg"), "image/jpeg"))],
        )
        assert bounded_res.status_code == 200
        assert bounded_res.json()["total"] == 0


@pytest.mark.asyncio
async def test_bounded_upload_read_rejects_oversized_streams_early(client, phase2_actors):
    """Verify read_upload_bytes_limited aborts oversized reads early on both visual search and photo upload."""
    headers = {"Authorization": f"Bearer {phase2_actors['token_owner']}"}
    rep_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "lost",
            "category_id": str(phase2_actors["cat_bags"].id),
            "item_name": "Backpack",
            "description": "Black travel backpack lost in station",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
        },
        headers=headers,
    )
    report_id = rep_res.json()["id"]

    class _HugeFakeUpload:
        size = None
        def __init__(self, total_chunks=200, chunk_size=65536):
            self.calls = 0
            self.total_chunks = total_chunks
            self.chunk_size = chunk_size
        async def read(self, n=-1):
            if self.calls >= self.total_chunks:
                return b""
            self.calls += 1
            return b"A" * self.chunk_size

    fake_up = _HugeFakeUpload(total_chunks=200, chunk_size=65536)  # ~13 MB
    with pytest.raises(ValidationError):
        await StorageService.read_upload_bytes_limited(fake_up, max_bytes=5 * 1024 * 1024)
    # Must stop immediately after crossing 5 MB (~81 chunks), NOT read all 200 chunks!
    assert fake_up.calls < 90

    oversized_bytes = b"0" * (settings.MAX_FILE_SIZE_MB * 1024 * 1024 + 1024)
    res_up = await client.post(
        f"/api/v1/reports/{report_id}/photos",
        files=[("files", ("big.jpg", oversized_bytes, "image/jpeg"))],
        headers=headers,
    )
    assert res_up.status_code == 422

    res_vs = await client.post(
        "/api/v1/search/visual",
        files=[("file", ("big.jpg", oversized_bytes, "image/jpeg"))],
    )
    assert res_vs.status_code == 422


@pytest.mark.asyncio
async def test_photo_deletion_auth_status_guard_db_atomicity_and_handover_match_expiry(
    client, db_session, phase2_actors
):
    """Verify unauthorized delete block, status guards, storage preserved on DB commit error, primary promotion, and handover/admin match expiry."""
    headers_owner = {"Authorization": f"Bearer {phase2_actors['token_owner']}"}
    headers_finder = {"Authorization": f"Bearer {phase2_actors['token_finder']}"}
    headers_stranger = {"Authorization": f"Bearer {phase2_actors['token_stranger']}"}

    lost_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "lost",
            "category_id": str(phase2_actors["cat_watches"].id),
            "item_name": "Casio F-91W Watch",
            "brand": "Casio",
            "description": "Digital wristwatch misplaced at transit bay",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
        },
        headers=headers_owner,
    )
    lost_id = lost_res.json()["id"]

    found_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "found",
            "category_id": str(phase2_actors["cat_watches"].id),
            "item_name": "Casio F-91W Watch",
            "brand": "Casio",
            "description": "Digital wristwatch found at transit bay",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
        },
        headers=headers_finder,
    )
    found_id = found_res.json()["id"]

    up_lost = await client.post(
        f"/api/v1/reports/{lost_id}/photos",
        files=[
            ("files", ("c0.jpg", _load_fixture_bytes("casio_0.jpg"), "image/jpeg")),
            ("files", ("c1.jpg", _load_fixture_bytes("casio_1.jpg"), "image/jpeg")),
        ],
        headers=headers_owner,
    )
    p1_id = up_lost.json()["photographs"][0]["id"]
    p1_path = up_lost.json()["photographs"][0]["file_path"]
    p2_id = up_lost.json()["photographs"][1]["id"]

    await client.post(
        f"/api/v1/reports/{found_id}/photos",
        files=[("files", ("found_c.jpg", _load_fixture_bytes("casio_1.jpg"), "image/jpeg"))],
        headers=headers_finder,
    )

    # Stranger cannot delete owner's photo
    stranger_del = await client.delete(
        f"/api/v1/reports/{lost_id}/photos/{p1_id}",
        headers=headers_stranger,
    )
    assert stranger_del.status_code == 403

    # Also update report and confirm notifications remain deduplicated (1 per user for this match)
    await client.patch(
        f"/api/v1/reports/{lost_id}",
        json={"landmark": "Platform 2"},
        headers=headers_owner,
    )
    notif_count = (
        await db_session.execute(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.user_id == phase2_actors["owner"].id,
                Notification.reference_type == "match",
            )
        )
    ).scalar_one()
    assert notif_count == 1

    # Simulate DB commit failure during photo deletion -> local storage file MUST remain intact!
    full_disk_path = StorageService.get_upload_base_dir() / p1_path
    assert full_disk_path.exists()
    with patch.object(StorageService, "delete_photo_files") as mock_del_storage:
        with patch.object(db_session, "commit", side_effect=RuntimeError("simulated db fail")):
            with pytest.raises(RuntimeError):
                from app.services.report_service import ReportService
                await ReportService(db_session).delete_photo_from_report(
                    uuid.UUID(lost_id), uuid.UUID(p1_id), phase2_actors["owner"]
                )
        assert not mock_del_storage.called
    await db_session.rollback()
    await db_session.refresh(phase2_actors["owner"])
    await db_session.refresh(phase2_actors["finder"])
    await db_session.refresh(phase2_actors["admin"])
    await db_session.refresh(phase2_actors["cat_watches"])
    await db_session.refresh(phase2_actors["cat_bags"])
    assert full_disk_path.exists()

    # Successful deletion promotes p2 to primary and deletes p1 from disk
    ok_del = await client.delete(
        f"/api/v1/reports/{lost_id}/photos/{p1_id}",
        headers=headers_owner,
    )
    assert ok_del.status_code == 200
    assert ok_del.json()["photographs"][0]["id"] == p2_id
    assert ok_del.json()["photographs"][0]["is_primary"] is True
    assert not full_disk_path.exists()

    # Transition report to RECOVERY_IN_PROGRESS -> deleting remaining photo is forbidden (422)
    rep_row = (await db_session.execute(select(Report).where(Report.id == uuid.UUID(lost_id)))).scalar_one()
    rep_row.status = ReportStatus.RECOVERY_IN_PROGRESS
    await db_session.commit()

    blocked_del = await client.delete(
        f"/api/v1/reports/{lost_id}/photos/{p2_id}",
        headers=headers_owner,
    )
    assert blocked_del.status_code == 422

    # Handover completion expires open AIMatch rows and hides them from /matches/my
    match_row = (
        await db_session.execute(
            select(AIMatch).where(
                AIMatch.lost_report_id == uuid.UUID(lost_id),
                AIMatch.found_report_id == uuid.UUID(found_id),
            )
        )
    ).scalar_one()
    claim = Claim(
        lost_report_id=uuid.UUID(lost_id),
        found_report_id=uuid.UUID(found_id),
        claimant_id=phase2_actors["owner"].id,
        match_id=match_row.id,
        status=ClaimStatus.APPROVED,
    )
    db_session.add(claim)
    await db_session.flush()
    handover = HandoverRecord(
        claim_id=claim.id,
        method=HandoverMethod.DIRECT_USER,
        status=HandoverStatus.IN_PROGRESS,
        owner_confirmed=True,
        finder_confirmed=False,
    )
    db_session.add(handover)
    await db_session.commit()

    await HandoverService.confirm_handover(
        db_session,
        handover.id,
        phase2_actors["finder"],
        HandoverConfirmRequest(notes="Returned cleanly"),
    )
    await db_session.refresh(match_row)
    assert match_row.status == MatchStatus.EXPIRED

    matches_after = await client.get("/api/v1/matches/my", params={"min_confidence": 0.40}, headers=headers_owner)
    assert matches_after.status_code == 200
    assert matches_after.json()["total"] == 0

    # Admin closing an active report also expires any remaining open matches
    lost_row_2 = Report(
        user_id=phase2_actors["owner"].id,
        category_id=phase2_actors["cat_bags"].id,
        type=ReportType.LOST,
        item_name="Tote Bag",
        description="Green tote bag",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
        status=ReportStatus.ACTIVE,
    )
    found_row_2 = Report(
        user_id=phase2_actors["finder"].id,
        category_id=phase2_actors["cat_bags"].id,
        type=ReportType.FOUND,
        item_name="Tote Bag",
        description="Green tote bag",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
        status=ReportStatus.ACTIVE,
    )
    db_session.add_all([lost_row_2, found_row_2])
    await db_session.flush()
    match_2 = AIMatch(
        lost_report_id=lost_row_2.id,
        found_report_id=found_row_2.id,
        overall_confidence=Decimal("0.8500"),
        status=MatchStatus.PENDING,
    )
    db_session.add(match_2)
    await db_session.commit()

    await AdminService.update_admin_report_status(
        db_session, phase2_actors["admin"], found_row_2.id, ReportStatus.CLOSED.value
    )
    await db_session.refresh(match_2)
    assert match_2.status == MatchStatus.EXPIRED


@pytest.mark.asyncio
async def test_mobileclip_inference_logging_validation_and_session_caching(caplog):
    """Verify 512-dim finite normalized embeddings, concise INFO logging, session caching, and failure handling."""
    VisualEmbeddingService.reset_session()
    with Image.open(FIXTURES_DIR / "casio_0.jpg") as im_c0:
        with caplog.at_level(logging.INFO, logger="app.services.visual_embedding_service"):
            emb1 = VisualEmbeddingService.extract_visual_features(im_c0)
            session_after_first = VisualEmbeddingService._session
            emb2 = VisualEmbeddingService.extract_visual_features(im_c0)
            session_after_second = VisualEmbeddingService._session

    # 1. Session initialization happens once and is cached across inferences
    assert session_after_first is not None
    assert session_after_second is session_after_first
    init_logs = [r for r in caplog.records if "Initialized MobileCLIP ONNX session" in r.message]
    assert len(init_logs) == 1

    # 2. 512-dim, finite, L2-normalized embedding
    for emb in (emb1, emb2):
        assert emb.shape == (512,)
        assert np.all(np.isfinite(emb))
        assert abs(float(np.linalg.norm(emb)) - 1.0) < 1e-5

    # 3. Minimal INFO success log confirms model/version, dim=512, norm~1.0
    success_logs = [r for r in caplog.records if "MobileCLIP inference completed" in r.message]
    assert len(success_logs) == 2
    msg = success_logs[0].message
    assert settings.VISUAL_MODEL_NAME in msg
    assert settings.AI_MODEL_VERSION in msg
    assert "dim=512" in msg
    assert "norm=1.000000" in msg
    assert "casio_0.jpg" not in msg

    # 4. Failure handling: non-finite ONNX output returns None via async wrapper and logs warning
    bad_session = MagicMock()
    bad_session.run.return_value = [np.full((1, 512), np.nan, dtype=np.float32)]
    caplog.clear()
    with patch.object(VisualEmbeddingService, "_get_session", return_value=(bad_session, "pixel_values")):
        with caplog.at_level(logging.INFO, logger="app.services.visual_embedding_service"):
            res_nan = await VisualEmbeddingService.extract_visual_features_async(_draw_watch_scene())
    assert res_nan is None
    assert any("MobileCLIP visual inference failed" in r.message for r in caplog.records)
    assert not any("MobileCLIP inference completed" in r.message for r in caplog.records)

    # 5. Failure handling: all-zero ONNX output raises synchronously and falls back to None asynchronously
    zero_session = MagicMock()
    zero_session.run.return_value = [np.zeros((1, 512), dtype=np.float32)]
    caplog.clear()
    with patch.object(VisualEmbeddingService, "_get_session", return_value=(zero_session, "pixel_values")):
        with pytest.raises(RuntimeError, match="near-zero or invalid embedding norm"):
            VisualEmbeddingService.extract_visual_features(_draw_watch_scene())
        with caplog.at_level(logging.INFO, logger="app.services.visual_embedding_service"):
            res_zero = await VisualEmbeddingService.extract_visual_features_async(_draw_watch_scene())
    assert res_zero is None
    assert any("MobileCLIP visual inference failed" in r.message for r in caplog.records)
    assert not any("MobileCLIP inference completed" in r.message for r in caplog.records)

    # 6. Failure handling: exception raised by session.run returns None cleanly
    err_session = MagicMock()
    err_session.run.side_effect = RuntimeError("mock ONNX runtime error")
    caplog.clear()
    with patch.object(VisualEmbeddingService, "_get_session", return_value=(err_session, "pixel_values")):
        with caplog.at_level(logging.INFO, logger="app.services.visual_embedding_service"):
            res_err = await VisualEmbeddingService.extract_visual_features_async(_draw_watch_scene())
    assert res_err is None
    assert any("MobileCLIP visual inference failed" in r.message for r in caplog.records)
    assert not any("MobileCLIP inference completed" in r.message for r in caplog.records)
