"""
FindNest Cloudinary Storage, Remote Embedding & Image Security Tests.

Unit and integration tests verifying:
- Cloudinary upload mocking and metadata persistence
- Cloudinary asset deletion mocking
- Failure handling (no silent fallback to ephemeral disk)
- Missing credentials configuration validation
- Remote image fetching and visual embedding generation
- Database embedding cache reuse
- Image access authorization on cancelled/closed reports (privacy protection)
- Public discovery on active reports
"""

import io
from datetime import date
from unittest.mock import AsyncMock, MagicMock, patch
import numpy as np
from PIL import Image
import pytest
import pytest_asyncio

from app.core.config import settings
from app.core.exceptions import ConfigurationError, StorageError
from app.core.security import create_access_token, hash_password
from app.models.category import Category
from app.models.match import ImageEmbedding
from app.models.report import Report, ReportPhotograph, ReportStatus, ReportType
from app.models.user import AccountStatus, User, UserRole
from app.services.storage_service import StorageService
from app.services.visual_embedding_service import VisualEmbeddingService


def create_in_memory_image(
    format_name: str = "JPEG",
    color: str = "red",
    size: tuple[int, int] = (150, 150),
) -> bytes:
    """Helper to generate valid in-memory images."""
    buf = io.BytesIO()
    img = Image.new("RGB", size, color=color)
    img.save(buf, format=format_name)
    return buf.getvalue()


@pytest_asyncio.fixture
async def setup_test_data(db_session):
    """Set up category and users."""
    cat = Category(name="Electronics", slug="electronics", icon="Smartphone")
    owner = User(
        email="owner_storage@findnest.in",
        password_hash=hash_password("Password123!"),
        first_name="Alice",
        last_name="Owner",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    stranger = User(
        email="stranger_storage@findnest.in",
        password_hash=hash_password("Password123!"),
        first_name="Bob",
        last_name="Stranger",
        role=UserRole.INDIVIDUAL,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    officer = User(
        email="officer_storage@findnest.in",
        password_hash=hash_password("Password123!"),
        first_name="Charlie",
        last_name="Officer",
        role=UserRole.SECURITY_OFFICER,
        status=AccountStatus.ACTIVE,
        email_verified=True,
    )
    db_session.add_all([cat, owner, stranger, officer])
    await db_session.commit()
    await db_session.refresh(cat)
    await db_session.refresh(owner)
    await db_session.refresh(stranger)
    await db_session.refresh(officer)
    return {
        "cat": cat,
        "owner": owner,
        "stranger": stranger,
        "officer": officer,
        "token_owner": create_access_token(str(owner.id)),
        "token_stranger": create_access_token(str(stranger.id)),
        "token_officer": create_access_token(str(officer.id)),
    }


@pytest.mark.asyncio
async def test_cloudinary_upload_and_metadata_persistence(client, setup_test_data):
    """Verify that when Cloudinary is configured, photos upload to Cloudinary and store correct URLs."""
    data = setup_test_data
    headers = {"Authorization": f"Bearer {data['token_owner']}"}

    # Create report
    rep_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "lost",
            "category_id": str(data["cat"].id),
            "item_name": "Cloudinary Test Bag",
            "description": "Black leather bag",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
        },
        headers=headers,
    )
    report_id = rep_res.json()["id"]

    mock_upload_response = {
        "public_id": f"findnest/reports/{report_id}/photo_123",
        "secure_url": f"https://res.cloudinary.com/findnest/image/upload/v1234/findnest/reports/{report_id}/photo_123.jpg",
        "url": f"http://res.cloudinary.com/findnest/image/upload/v1234/findnest/reports/{report_id}/photo_123.jpg",
        "bytes": 45000,
    }

    img_bytes = create_in_memory_image(color="purple")

    with patch.object(settings, "STORAGE_BACKEND", "cloudinary"), \
         patch.object(settings, "CLOUDINARY_CLOUD_NAME", "findnest-test"), \
         patch.object(settings, "CLOUDINARY_API_KEY", "111222333"), \
         patch.object(settings, "CLOUDINARY_API_SECRET", "sec_444555"), \
         patch("cloudinary.uploader.upload", return_value=mock_upload_response) as mock_upload, \
         patch("cloudinary.utils.cloudinary_url", return_value=(f"https://res.cloudinary.com/findnest/image/upload/c_fill,h_256,w_256/findnest/reports/{report_id}/photo_123.webp", {})):

        upload_res = await client.post(
            f"/api/v1/reports/{report_id}/photos",
            files=[("files", ("test.jpg", img_bytes, "image/jpeg"))],
            headers=headers,
        )

        assert upload_res.status_code == 201
        res_data = upload_res.json()
        assert len(res_data["photographs"]) == 1
        photo = res_data["photographs"][0]

        assert photo["file_path"] == f"findnest/reports/{report_id}/photo_123"
        assert photo["file_url"].startswith("https://res.cloudinary.com/")
        assert photo["thumbnail_url"].startswith("https://res.cloudinary.com/")
        assert mock_upload.called


@pytest.mark.asyncio
async def test_cloudinary_upload_failure_does_not_silently_fallback(client, setup_test_data):
    """Verify that Cloudinary network/API failure produces a clean 500 error instead of silently writing to local disk."""
    data = setup_test_data
    headers = {"Authorization": f"Bearer {data['token_owner']}"}

    rep_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "lost",
            "category_id": str(data["cat"].id),
            "item_name": "Failure Test Item",
            "description": "Item to test error handling",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
        },
        headers=headers,
    )
    report_id = rep_res.json()["id"]
    img_bytes = create_in_memory_image(color="green")

    with patch.object(settings, "STORAGE_BACKEND", "cloudinary"), \
         patch.object(settings, "CLOUDINARY_CLOUD_NAME", "findnest-test"), \
         patch.object(settings, "CLOUDINARY_API_KEY", "111222333"), \
         patch.object(settings, "CLOUDINARY_API_SECRET", "sec_444555"), \
         patch("cloudinary.uploader.upload", side_effect=Exception("Cloudinary service connection timeout")):

        upload_res = await client.post(
            f"/api/v1/reports/{report_id}/photos",
            files=[("files", ("fail.jpg", img_bytes, "image/jpeg"))],
            headers=headers,
        )

        assert upload_res.status_code == 500
        error_json = upload_res.json()
        assert "Cloudinary upload failed" in error_json["message"]


@pytest.mark.asyncio
async def test_cloudinary_missing_credentials_configuration_error(client, setup_test_data):
    """Verify that having STORAGE_BACKEND=cloudinary without credentials raises ConfigurationError."""
    data = setup_test_data
    headers = {"Authorization": f"Bearer {data['token_owner']}"}

    rep_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "lost",
            "category_id": str(data["cat"].id),
            "item_name": "Config Test Item",
            "description": "Testing missing config",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
        },
        headers=headers,
    )
    report_id = rep_res.json()["id"]
    img_bytes = create_in_memory_image(color="yellow")

    with patch.object(settings, "STORAGE_BACKEND", "cloudinary"), \
         patch.object(settings, "CLOUDINARY_CLOUD_NAME", ""), \
         patch.object(settings, "CLOUDINARY_API_KEY", ""), \
         patch.object(settings, "CLOUDINARY_API_SECRET", ""):

        upload_res = await client.post(
            f"/api/v1/reports/{report_id}/photos",
            files=[("files", ("test.jpg", img_bytes, "image/jpeg"))],
            headers=headers,
        )

        assert upload_res.status_code == 500
        error_json = upload_res.json()
        assert "missing from environment" in error_json["message"]


@pytest.mark.asyncio
async def test_cloudinary_photo_deletion_removes_remote_asset(client, setup_test_data):
    """Verify that deleting a photo removes the remote asset via cloudinary.uploader.destroy."""
    data = setup_test_data
    headers = {"Authorization": f"Bearer {data['token_owner']}"}

    rep_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "lost",
            "category_id": str(data["cat"].id),
            "item_name": "Deletion Test Item",
            "description": "Item for delete testing",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
        },
        headers=headers,
    )
    report_id = rep_res.json()["id"]
    img_bytes = create_in_memory_image(color="orange")

    mock_upload_response = {
        "public_id": f"findnest/reports/{report_id}/photo_to_del",
        "secure_url": f"https://res.cloudinary.com/findnest/reports/{report_id}/photo_to_del.jpg",
        "bytes": 25000,
    }

    with patch.object(settings, "STORAGE_BACKEND", "cloudinary"), \
         patch.object(settings, "CLOUDINARY_CLOUD_NAME", "findnest-test"), \
         patch.object(settings, "CLOUDINARY_API_KEY", "111222333"), \
         patch.object(settings, "CLOUDINARY_API_SECRET", "sec_444555"), \
         patch("cloudinary.uploader.upload", return_value=mock_upload_response), \
         patch("cloudinary.utils.cloudinary_url", return_value=("https://res.cloudinary.com/thumb.webp", {})):

        upload_res = await client.post(
            f"/api/v1/reports/{report_id}/photos",
            files=[("files", ("del.jpg", img_bytes, "image/jpeg"))],
            headers=headers,
        )
        photo_id = upload_res.json()["photographs"][0]["id"]

        with patch("cloudinary.uploader.destroy", return_value={"result": "ok"}) as mock_destroy:
            del_res = await client.delete(
                f"/api/v1/reports/{report_id}/photos/{photo_id}",
                headers=headers,
            )
            assert del_res.status_code == 200
            assert len(del_res.json()["photographs"]) == 0
            assert mock_destroy.called
            assert mock_destroy.call_args[0][0] == f"findnest/reports/{report_id}/photo_to_del"


@pytest.mark.asyncio
async def test_remote_image_embedding_generation_and_cache(db_session, setup_test_data):
    """Verify that remote Cloudinary images are retrieved via HTTP and cached in ImageEmbedding."""
    data = setup_test_data

    # Create dummy report and photograph with remote URL
    report = Report(
        user_id=data["owner"].id,
        category_id=data["cat"].id,
        type=ReportType.FOUND,
        status=ReportStatus.ACTIVE,
        item_name="Remote Headphone",
        description="Wireless headphone found in metro",
        state="Telangana",
        district="Hyderabad",
        event_date=date.today(),
    )
    db_session.add(report)
    await db_session.commit()
    await db_session.refresh(report)

    photo = ReportPhotograph(
        report_id=report.id,
        file_path=f"findnest/reports/{report.id}/remote_asset_abc",
        file_url="https://res.cloudinary.com/findnest/reports/headphone.jpg",
        thumbnail_url="https://res.cloudinary.com/findnest/reports/thumb_headphone.jpg",
        content_type="image/jpeg",
        file_size=32000,
        is_primary=True,
    )
    db_session.add(photo)
    await db_session.commit()
    await db_session.refresh(photo)

    sample_img_bytes = create_in_memory_image(color="navy")

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.content = sample_img_bytes

    # First run: should fetch remote image and persist embedding
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = mock_response
        emb = await VisualEmbeddingService.get_or_create_photo_embedding(db_session, photo)

        assert emb is not None
        assert emb.shape == (512,)
        assert np.isclose(np.linalg.norm(emb), 1.0, atol=1e-4)
        assert mock_get.called

    # Second run: should retrieve cached embedding without calling remote HTTP
    with patch("httpx.AsyncClient.get", new_callable=AsyncMock) as mock_get_second:
        cached_emb = await VisualEmbeddingService.get_or_create_photo_embedding(db_session, photo)
        assert cached_emb is not None
        assert np.allclose(emb, cached_emb)
        assert not mock_get_second.called


@pytest.mark.asyncio
async def test_unauthorized_image_access_on_cancelled_report(client, setup_test_data, db_session):
    """Verify that photographs of cancelled/closed reports cannot be viewed by unauthorized users."""
    data = setup_test_data
    headers_owner = {"Authorization": f"Bearer {data['token_owner']}"}
    headers_stranger = {"Authorization": f"Bearer {data['token_stranger']}"}
    headers_officer = {"Authorization": f"Bearer {data['token_officer']}"}

    # 1. Create report and upload photo
    rep_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "lost",
            "category_id": str(data["cat"].id),
            "item_name": "Private Document Wallet",
            "description": "Contains private identity cards",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
        },
        headers=headers_owner,
    )
    report_id = rep_res.json()["id"]
    img_bytes = create_in_memory_image(color="brown")

    upload_res = await client.post(
        f"/api/v1/reports/{report_id}/photos",
        files=[("files", ("id_card.jpg", img_bytes, "image/jpeg"))],
        headers=headers_owner,
    )
    photo_id = upload_res.json()["photographs"][0]["id"]

    # 2. When active, public discovery allows viewing photo
    view_active = await client.get(f"/api/v1/reports/photos/{photo_id}/file")
    assert view_active.status_code == 200

    # 3. Cancel the report via DELETE /api/v1/reports/{report_id}
    cancel_res = await client.delete(f"/api/v1/reports/{report_id}", headers=headers_owner)
    assert cancel_res.status_code == 200

    # 4. Anonymous request -> 403 Forbidden
    view_anon = await client.get(f"/api/v1/reports/photos/{photo_id}/file")
    assert view_anon.status_code == 403

    # 5. Stranger request -> 403 Forbidden
    view_stranger = await client.get(
        f"/api/v1/reports/photos/{photo_id}/file", headers=headers_stranger
    )
    assert view_stranger.status_code == 403

    # 6. Report owner -> 200 OK
    view_owner = await client.get(
        f"/api/v1/reports/photos/{photo_id}/file", headers=headers_owner
    )
    assert view_owner.status_code == 200

    # 7. Security officer -> 200 OK
    view_officer = await client.get(
        f"/api/v1/reports/photos/{photo_id}/file", headers=headers_officer
    )
    assert view_officer.status_code == 200


@pytest.mark.asyncio
async def test_max_file_size_and_upload_alias_configuration(monkeypatch):
    """Verify MAX_FILE_SIZE_MB accepts MAX_UPLOAD_SIZE_MB alias and updates StorageService dynamically."""
    from app.core.config import Settings

    monkeypatch.delenv("MAX_FILE_SIZE_MB", raising=False)
    monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", "7")
    s_alias = Settings(_env_file=None)
    assert s_alias.MAX_FILE_SIZE_MB == 7

    monkeypatch.setenv("MAX_FILE_SIZE_MB", "3")
    s_primary = Settings(_env_file=None)
    assert s_primary.MAX_FILE_SIZE_MB == 3

    with patch.object(settings, "MAX_FILE_SIZE_MB", 1):
        assert StorageService.get_max_file_bytes() == 1024 * 1024


@pytest.mark.asyncio
async def test_configured_max_photos_per_report_enforced(client, setup_test_data):
    """Verify upload endpoint respects settings.MAX_PHOTOS_PER_REPORT instead of a hardcoded count."""
    data = setup_test_data
    headers = {"Authorization": f"Bearer {data['token_owner']}"}

    rep_res = await client.post(
        "/api/v1/reports/",
        json={
            "type": "lost",
            "category_id": str(data["cat"].id),
            "item_name": "Photo Cap Test Item",
            "description": "Testing configurable max photos limit",
            "state": "Telangana",
            "district": "Hyderabad",
            "event_date": str(date.today()),
        },
        headers=headers,
    )
    assert rep_res.status_code == 201
    report_id = rep_res.json()["id"]

    files = [
        ("files", (f"item_{i}.jpg", create_in_memory_image(color="blue"), "image/jpeg"))
        for i in range(3)
    ]

    with patch.object(settings, "MAX_PHOTOS_PER_REPORT", 2):
        res_exceed = await client.post(
            f"/api/v1/reports/{report_id}/photos",
            files=files,
            headers=headers,
        )
        assert res_exceed.status_code == 422
        assert "2 photos" in res_exceed.json()["message"]
