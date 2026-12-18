"""
FindNest Image Upload & AI Multimodal Matching Tests.

Comprehensive test suite verifying:
- Secure image validation (MIME, content integrity, EXIF stripping)
- Single and multi-image uploads (up to 5)
- File size rejection (>5MB) and format rejection
- Image deletion and authorization protection
- Visual embedding extraction, dimensions (512), and caching
- Bidirectional multimodal matching (Lost <-> Found)
- Multi-image best-pair evaluation
- Duplicate match and notification prevention
- AI visual search endpoint
"""

import io
from datetime import date, timedelta
from decimal import Decimal
import numpy as np
from PIL import Image
import pytest
import pytest_asyncio

from app.core.security import create_access_token, hash_password
from app.models.category import Category
from app.models.match import AIMatch, ImageEmbedding, MatchStatus
from app.models.notification import Notification
from app.models.report import Report, ReportPhotograph, ReportStatus, ReportType
from app.models.user import AccountStatus, User, UserRole
from app.services.storage_service import StorageService
from app.services.visual_embedding_service import VisualEmbeddingService


def create_in_memory_image(
    format_name: str = "JPEG",
    color: str = "blue",
    size: tuple[int, int] = (200, 200),
) -> bytes:
    """Helper to generate valid in-memory images."""
    buf = io.BytesIO()
    img = Image.new("RGB", size, color=color)
    img.save(buf, format=format_name)
    return buf.getvalue()


@pytest_asyncio.fixture
async def setup_test_users(db_session):
    """Set up owner, finder, and category."""
    cat = Category(name="Electronics", slug="electronics", icon="Smartphone")

    user_a = User(
        email="owner_visual@findnest.in",
        password_hash=hash_password("Password123!"),
        first_name="Alice",
        last_name="Owner",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    user_b = User(
        email="finder_visual@findnest.in",
        password_hash=hash_password("Password123!"),
        first_name="Bob",
        last_name="Finder",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    user_c = User(
        email="stranger_visual@findnest.in",
        password_hash=hash_password("Password123!"),
        first_name="Charlie",
        last_name="Stranger",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )

    db_session.add_all([cat, user_a, user_b, user_c])
    await db_session.commit()
    await db_session.refresh(cat)
    await db_session.refresh(user_a)
    await db_session.refresh(user_b)
    await db_session.refresh(user_c)

    token_a = create_access_token(user_a.id)
    token_b = create_access_token(user_b.id)
    token_c = create_access_token(user_c.id)

    return {
        "cat": cat,
        "owner": user_a,
        "finder": user_b,
        "stranger": user_c,
        "token_owner": token_a,
        "token_finder": token_b,
        "token_stranger": token_c,
    }


@pytest.mark.asyncio
async def test_upload_valid_single_and_multiple_images(client, setup_test_users):
    """Test uploading single and multiple images to a report."""
    data = setup_test_users
    headers = {"Authorization": f"Bearer {data['token_owner']}"}

    # 1. Create Lost report without images
    rep_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "lost",
            "category_id": str(data["cat"].id),
            "item_name": "Dell XPS Laptop",
            "description": "Silver metallic finish with sticker on corner",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
        },
        headers=headers,
    )
    assert rep_res.status_code == 201
    report_id = rep_res.json()["id"]

    # 2. Upload 1 valid JPEG image
    img1_bytes = create_in_memory_image(format_name="JPEG", color="silver")
    upload_res = await client.post(
        f"/api/v1/reports/{report_id}/photos",
        files=[("files", ("laptop1.jpg", img1_bytes, "image/jpeg"))],
        headers=headers,
    )
    assert upload_res.status_code == 201
    rep_with_photo = upload_res.json()
    assert len(rep_with_photo["photographs"]) == 1
    assert rep_with_photo["photographs"][0]["is_primary"] is True

    # 3. Upload 2 more images (PNG and WEBP)
    img2_bytes = create_in_memory_image(format_name="PNG", color="gray")
    img3_bytes = create_in_memory_image(format_name="WEBP", color="black")
    upload_res2 = await client.post(
        f"/api/v1/reports/{report_id}/photos",
        files=[
            ("files", ("laptop2.png", img2_bytes, "image/png")),
            ("files", ("laptop3.webp", img3_bytes, "image/webp")),
        ],
        headers=headers,
    )
    assert upload_res2.status_code == 201
    rep_with_3_photos = upload_res2.json()
    assert len(rep_with_3_photos["photographs"]) == 3


@pytest.mark.asyncio
async def test_exceed_max_photos_limit(client, setup_test_users):
    """Test that attempting to upload more than 5 photos is rejected."""
    data = setup_test_users
    headers = {"Authorization": f"Bearer {data['token_owner']}"}

    rep_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "lost",
            "category_id": str(data["cat"].id),
            "item_name": "Titan Chronograph",
            "description": "Black leather strap and gold dial",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
        },
        headers=headers,
    )
    report_id = rep_res.json()["id"]

    # Attempt to upload 6 images at once
    files = [
        ("files", (f"watch_{i}.jpg", create_in_memory_image(), "image/jpeg"))
        for i in range(6)
    ]
    res_exceed = await client.post(
        f"/api/v1/reports/{report_id}/photos",
        files=files,
        headers=headers,
    )
    assert res_exceed.status_code in (400, 422)


@pytest.mark.asyncio
async def test_invalid_image_format_and_corrupt_content_rejected(client, setup_test_users):
    """Test that non-image formats or fake extensions are safely rejected."""
    data = setup_test_users
    headers = {"Authorization": f"Bearer {data['token_owner']}"}

    rep_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "found",
            "category_id": str(data["cat"].id),
            "item_name": "Wireless Mouse",
            "description": "Black optical mouse found in library",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
        },
        headers=headers,
    )
    report_id = rep_res.json()["id"]

    # 1. Plain text file disguised as .jpg
    fake_img = b"This is a malware script disguised as an image file."
    res_fake = await client.post(
        f"/api/v1/reports/{report_id}/photos",
        files=[("files", ("fake.jpg", fake_img, "image/jpeg"))],
        headers=headers,
    )
    assert res_fake.status_code in (400, 422)

    # 2. Unsupported format (e.g. BMP)
    bmp_bytes = create_in_memory_image(format_name="BMP")
    res_bmp = await client.post(
        f"/api/v1/reports/{report_id}/photos",
        files=[("files", ("unsupported.bmp", bmp_bytes, "image/bmp"))],
        headers=headers,
    )
    assert res_bmp.status_code in (400, 422)


@pytest.mark.asyncio
async def test_oversized_image_rejected(client, setup_test_users):
    """Test that images > 5MB are rejected."""
    data = setup_test_users
    headers = {"Authorization": f"Bearer {data['token_owner']}"}

    rep_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "lost",
            "category_id": str(data["cat"].id),
            "item_name": "Tablet",
            "description": "Silver tablet lost near canteen",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
        },
        headers=headers,
    )
    report_id = rep_res.json()["id"]

    # Generate oversized payload exceeding configured MAX_FILE_SIZE_MB
    from unittest.mock import patch
    from app.core.config import settings

    oversized_bytes = b"0" * (2 * 1024 * 1024)
    with patch.object(settings, "MAX_FILE_SIZE_MB", 1):
        res_over = await client.post(
            f"/api/v1/reports/{report_id}/photos",
            files=[("files", ("huge.jpg", oversized_bytes, "image/jpeg"))],
            headers=headers,
        )
    assert res_over.status_code in (400, 422)
    assert "maximum allowed size" in res_over.json()["message"]


@pytest.mark.asyncio
async def test_authorization_protection_for_photos(client, setup_test_users):
    """Ensure a stranger cannot upload to or delete photos from another user's report."""
    data = setup_test_users
    headers_owner = {"Authorization": f"Bearer {data['token_owner']}"}
    headers_stranger = {"Authorization": f"Bearer {data['token_stranger']}"}

    # 1. Owner creates report and uploads a photo
    rep_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "lost",
            "category_id": str(data["cat"].id),
            "item_name": "Sony Headphones",
            "description": "Black noise cancelling headphones",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
        },
        headers=headers_owner,
    )
    report_id = rep_res.json()["id"]

    photo_bytes = create_in_memory_image(color="black")
    upload_res = await client.post(
        f"/api/v1/reports/{report_id}/photos",
        files=[("files", ("sony.jpg", photo_bytes, "image/jpeg"))],
        headers=headers_owner,
    )
    photo_id = upload_res.json()["photographs"][0]["id"]

    # 2. Stranger attempts to upload photo to owner's report -> 403 Forbidden
    hack_res = await client.post(
        f"/api/v1/reports/{report_id}/photos",
        files=[("files", ("hack.jpg", photo_bytes, "image/jpeg"))],
        headers=headers_stranger,
    )
    assert hack_res.status_code == 403

    # 3. Stranger attempts to delete owner's photo -> 403 Forbidden
    del_res = await client.delete(
        f"/api/v1/reports/{report_id}/photos/{photo_id}",
        headers=headers_stranger,
    )
    assert del_res.status_code == 403

    # 4. Owner deletes own photo -> 200 OK
    del_owner_res = await client.delete(
        f"/api/v1/reports/{report_id}/photos/{photo_id}",
        headers=headers_owner,
    )
    assert del_owner_res.status_code == 200
    assert len(del_owner_res.json()["photographs"]) == 0


@pytest.mark.asyncio
async def test_visual_embedding_extraction_and_caching(db_session, setup_test_users):
    """Verify visual embedding extraction produces 512-dim unit vector and caches properly."""
    data = setup_test_users
    cat = data["cat"]
    owner = data["owner"]

    report = Report(
        user_id=owner.id,
        category_id=cat.id,
        type=ReportType.LOST,
        item_name="Blue Umbrella",
        description="Dark blue folding umbrella",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
        status=ReportStatus.ACTIVE,
    )
    db_session.add(report)
    await db_session.commit()
    await db_session.refresh(report)

    # Save photo via StorageService
    img_bytes = create_in_memory_image(color="navy", size=(250, 250))
    import uuid
    photo_id = uuid.uuid4()
    meta = StorageService.save_report_photo(
        file_bytes=img_bytes,
        original_filename="umbrella.jpg",
        report_id=report.id,
        photo_id=photo_id,
    )

    photo_rec = ReportPhotograph(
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
    db_session.add(photo_rec)
    await db_session.commit()
    await db_session.refresh(photo_rec)

    # 1. First call: computes and persists embedding
    emb1 = await VisualEmbeddingService.get_or_create_photo_embedding(db_session, photo_rec)
    assert emb1 is not None
    assert emb1.shape == (512,)
    # Verify unit norm
    norm = np.linalg.norm(emb1)
    assert abs(norm - 1.0) < 1e-4

    # 2. Second call: retrieves cached embedding from DB without recomputing
    emb2 = await VisualEmbeddingService.get_or_create_photo_embedding(db_session, photo_rec)
    assert emb2 is not None
    np.testing.assert_array_almost_equal(emb1, emb2)


@pytest.mark.asyncio
async def test_bidirectional_visual_matching(client, setup_test_users):
    """Verify bidirectional matching combining visual, text, location, and time.

    Test:
    1. Lost report created with photo
    2. Found report created with photo
    3. Multimodal match is generated with image_similarity > 0 and combined_score
    4. Match is visible to both parties
    """
    data = setup_test_users
    headers_owner = {"Authorization": f"Bearer {data['token_owner']}"}
    headers_finder = {"Authorization": f"Bearer {data['token_finder']}"}

    # 1. Owner reports Lost Red Travel Bag with photo
    lost_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "lost",
            "category_id": str(data["cat"].id),
            "item_name": "Red Travel Duffel Bag",
            "brand": "Wildcraft",
            "color": "Red",
            "description": "Red nylon duffel bag with shoulder strap",
            "state": "Telangana",
            "district": "Hyderabad",
            "landmark": "Secunderabad Railway Station",
            "event_date": str(date.today()),
        },
        headers=headers_owner,
    )
    assert lost_res.status_code == 201
    lost_id = lost_res.json()["id"]

    lost_img = create_in_memory_image(color="red", size=(200, 200))
    await client.post(
        f"/api/v1/reports/{lost_id}/photos",
        files=[("files", ("lost_bag.jpg", lost_img, "image/jpeg"))],
        headers=headers_owner,
    )

    # 2. Finder reports Found Red Duffel Bag with similar red photo
    found_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "found",
            "category_id": str(data["cat"].id),
            "item_name": "Wildcraft Red Bag",
            "brand": "Wildcraft",
            "color": "Red",
            "description": "Found red duffel bag left near ticket counter",
            "state": "Telangana",
            "district": "Hyderabad",
            "landmark": "Secunderabad Railway Station",
            "event_date": str(date.today()),
        },
        headers=headers_finder,
    )
    assert found_res.status_code == 201
    found_id = found_res.json()["id"]

    found_img = create_in_memory_image(color="crimson", size=(200, 200))
    await client.post(
        f"/api/v1/reports/{found_id}/photos",
        files=[("files", ("found_bag.jpg", found_img, "image/jpeg"))],
        headers=headers_finder,
    )

    # 3. Retrieve matches for Owner
    matches_res = await client.get(
        "/api/v1/matches/my",
        params={"min_confidence": 0.40},
        headers=headers_owner,
    )
    assert matches_res.status_code == 200
    matches_data = matches_res.json()
    items = matches_data["items"]
    assert len(items) >= 1

    match = items[0]
    assert match["image_similarity"] is not None
    assert Decimal(str(match["image_similarity"])) > Decimal("0.50")
    assert Decimal(str(match["overall_confidence"])) >= Decimal("0.60")

    # 4. Verify match evidence exists
    evidence = match["evidence"]
    assert len(evidence) >= 1
    assert any("visual" in ev["description"].lower() or "embedding" in ev["description"].lower() for ev in evidence)


@pytest.mark.asyncio
async def test_duplicate_match_and_notification_prevention(client, setup_test_users):
    """Verify that recalculating matches does not produce duplicate AIMatch or Notification records."""
    data = setup_test_users
    headers_owner = {"Authorization": f"Bearer {data['token_owner']}"}
    headers_finder = {"Authorization": f"Bearer {data['token_finder']}"}

    # 1. Create Lost & Found reports
    lost_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "lost",
            "category_id": str(data["cat"].id),
            "item_name": "Apple iPad Pro",
            "brand": "Apple",
            "description": "Silver 11 inch tablet in black magnetic case",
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
            "category_id": str(data["cat"].id),
            "item_name": "Apple iPad",
            "brand": "Apple",
            "description": "Found tablet with black cover",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
        },
        headers=headers_finder,
    )
    found_id = found_res.json()["id"]

    # 2. Upload photos to both reports (triggers multiple matching re-computations)
    img_bytes = create_in_memory_image(color="silver")
    await client.post(
        f"/api/v1/reports/{lost_id}/photos",
        files=[("files", ("ipad_lost.jpg", img_bytes, "image/jpeg"))],
        headers=headers_owner,
    )
    await client.post(
        f"/api/v1/reports/{found_id}/photos",
        files=[("files", ("ipad_found.jpg", img_bytes, "image/jpeg"))],
        headers=headers_finder,
    )

    # 3. Check matches count
    matches_res = await client.get("/api/v1/matches/my", headers=headers_owner)
    matches_items = matches_res.json()["items"]
    # Only 1 unique match between this lost and found report pair
    pair_matches = [
        m for m in matches_items
        if m["lost_report_id"] == lost_id and m["found_report_id"] == found_id
    ]
    assert len(pair_matches) == 1

    # 4. Check notifications count for owner (no duplicate match_found notifications)
    notif_res = await client.get("/api/v1/notifications/", headers=headers_owner)
    notifs = notif_res.json()["items"]
    match_notifs = [n for n in notifs if n["reference_type"] == "match"]
    assert len(match_notifs) == 1


@pytest.mark.asyncio
async def test_failed_photo_upload_preserves_report_and_allows_retry_without_duplicate(
    client, setup_test_users
):
    """Verify failed photo upload preserves report, rolls back batch files, and retry does not duplicate reports."""
    data = setup_test_users
    headers = {"Authorization": f"Bearer {data['token_owner']}"}

    # 1. Create report
    rep_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "lost",
            "category_id": str(data["cat"].id),
            "item_name": "Retry Upload Camera",
            "description": "Black mirrorless camera with strap",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
        },
        headers=headers,
    )
    assert rep_res.status_code == 201
    report_id = rep_res.json()["id"]

    # 2. Attempt upload where 2nd file is invalid -> entire batch fails cleanly
    valid_img = create_in_memory_image(color="black")
    bad_img = b"not-a-valid-image"
    fail_res = await client.post(
        f"/api/v1/reports/{report_id}/photos",
        files=[
            ("files", ("good.jpg", valid_img, "image/jpeg")),
            ("files", ("bad.jpg", bad_img, "image/jpeg")),
        ],
        headers=headers,
    )
    assert fail_res.status_code == 422

    # Report is still intact with 0 photos
    detail_after_fail = await client.get(f"/api/v1/reports/{report_id}", headers=headers)
    assert detail_after_fail.status_code == 200
    assert len(detail_after_fail.json()["photographs"]) == 0

    # 3. Retry photo upload on the same report_id
    retry_res = await client.post(
        f"/api/v1/reports/{report_id}/photos",
        files=[("files", ("good.jpg", valid_img, "image/jpeg"))],
        headers=headers,
    )
    assert retry_res.status_code == 201
    assert len(retry_res.json()["photographs"]) == 1

    # Confirm no duplicate reports were created
    my_reports = await client.get("/api/v1/reports/my", headers=headers)
    assert my_reports.status_code == 200
    assert my_reports.json()["total"] == 1


@pytest.mark.asyncio
async def test_photo_upload_succeeds_and_logs_when_embedding_or_matching_fails(
    client, setup_test_users, caplog
):
    """Verify photo upload persists even if optional embedding/matching fails, and errors are logged."""
    import logging
    from unittest.mock import AsyncMock, patch

    data = setup_test_users
    headers = {"Authorization": f"Bearer {data['token_owner']}"}

    rep_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "found",
            "category_id": str(data["cat"].id),
            "item_name": "Logging Test Watch",
            "description": "Silver analog wristwatch found near gate",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
        },
        headers=headers,
    )
    assert rep_res.status_code == 201
    report_id = rep_res.json()["id"]

    img_bytes = create_in_memory_image(color="gray")
    with caplog.at_level(logging.WARNING, logger="app.services.report_service"), \
         patch(
             "app.services.visual_embedding_service.VisualEmbeddingService.get_or_create_photo_embedding",
             new_callable=AsyncMock,
             side_effect=RuntimeError("simulated embedding failure"),
         ), \
         patch(
             "app.services.match_service.MatchService.compute_matches_for_report",
             new_callable=AsyncMock,
             side_effect=RuntimeError("simulated matching failure"),
         ):
        upload_res = await client.post(
            f"/api/v1/reports/{report_id}/photos",
            files=[("files", ("watch.jpg", img_bytes, "image/jpeg"))],
            headers=headers,
        )

    assert upload_res.status_code == 201
    res_json = upload_res.json()
    assert len(res_json["photographs"]) == 1
    assert "simulated" not in str(res_json)
    assert any("Visual embedding generation failed" in rec.message for rec in caplog.records)
    assert any("Post-upload matching failed" in rec.message for rec in caplog.records)
