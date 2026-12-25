"""
FindNest Image Storage & Security Service.

Handles secure image file validation, format verification, EXIF sanitization
(especially GPS stripping), thumbnail generation, and persistent storage
(production Cloudinary CDN and local development storage).
"""

from __future__ import annotations

import io
import logging
import os
import re
import uuid
from pathlib import Path
from typing import Tuple

from PIL import Image

from app.core.config import settings
from app.core.exceptions import ConfigurationError, StorageError, ValidationError

logger = logging.getLogger(__name__)

ALLOWED_FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
MAX_FILE_BYTES = settings.MAX_FILE_SIZE_MB * 1024 * 1024
MAX_DIMENSION = 3840
THUMBNAIL_SIZE = (256, 256)


class StorageService:
    """Service for validating, processing, sanitizing, and persisting report photographs."""

    @classmethod
    def get_upload_base_dir(cls) -> Path:
        """Resolve absolute upload directory path for local storage."""
        p = Path(settings.UPLOAD_DIR)
        if not p.is_absolute():
            # Resolve relative to backend root
            backend_root = Path(__file__).resolve().parent.parent.parent
            p = backend_root / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @classmethod
    def get_private_evidence_base_dir(cls) -> Path:
        """Resolve isolated directory outside public static /uploads mount for private claim evidence."""
        base = cls.get_upload_base_dir().resolve().parent / "private_evidence"
        base.mkdir(parents=True, exist_ok=True)
        return base

    @classmethod
    def configure_cloudinary(cls) -> None:
        """Configure Cloudinary SDK using application settings.

        Raises:
            ConfigurationError: If any required Cloudinary credential is absent.
        """
        if (
            not settings.CLOUDINARY_CLOUD_NAME
            or not settings.CLOUDINARY_API_KEY
            or not settings.CLOUDINARY_API_SECRET
        ):
            raise ConfigurationError(
                "STORAGE_BACKEND is configured as 'cloudinary', but CLOUDINARY_CLOUD_NAME, "
                "CLOUDINARY_API_KEY, or CLOUDINARY_API_SECRET is missing from environment."
            )

        try:
            import cloudinary

            cloudinary.config(
                cloud_name=settings.CLOUDINARY_CLOUD_NAME,
                api_key=settings.CLOUDINARY_API_KEY,
                api_secret=settings.CLOUDINARY_API_SECRET,
                secure=True,
            )
        except ImportError:
            raise ConfigurationError(
                "Cloudinary SDK is not installed. Please install 'cloudinary' package."
            )

    @classmethod
    def get_max_file_bytes(cls) -> int:
        """Compute maximum allowed file size in bytes from current settings."""
        return settings.MAX_FILE_SIZE_MB * 1024 * 1024

    @classmethod
    async def read_upload_bytes_limited(
        cls, upload_file, max_bytes: int | None = None, chunk_size: int = 65536
    ) -> bytes:
        """Read an UploadFile in bounded chunks, rejecting oversized payloads before full buffering."""
        limit = max_bytes if max_bytes is not None else cls.get_max_file_bytes()
        declared_size = getattr(upload_file, "size", None)
        if isinstance(declared_size, int) and declared_size > limit:
            raise ValidationError(
                f"Image file exceeds maximum allowed size of {settings.MAX_FILE_SIZE_MB}MB."
            )

        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = await upload_file.read(chunk_size)
            if not chunk:
                break
            total += len(chunk)
            if total > limit:
                raise ValidationError(
                    f"Image file exceeds maximum allowed size of {settings.MAX_FILE_SIZE_MB}MB."
                )
            chunks.append(chunk)
        return b"".join(chunks)

    @classmethod
    def validate_and_sanitize_image(
        cls, file_bytes: bytes, filename: str
    ) -> Tuple[Image.Image, str, str]:
        """Validate actual file contents, enforce dimension/size constraints, and strip EXIF metadata.

        Returns:
            Tuple of (sanitized PIL Image, canonical extension, MIME content_type)
        """
        if not file_bytes:
            raise ValidationError("Empty image file provided.")

        if len(file_bytes) > cls.get_max_file_bytes():
            raise ValidationError(
                f"Image file exceeds maximum allowed size of {settings.MAX_FILE_SIZE_MB}MB."
            )

        # 1. Verify byte integrity via Pillow
        try:
            with Image.open(io.BytesIO(file_bytes)) as probe:
                probe.verify()
        except Exception:
            raise ValidationError("Corrupt or invalid image file content.")

        # 2. Re-open image for actual processing
        try:
            img = Image.open(io.BytesIO(file_bytes))
        except Exception:
            raise ValidationError("Unable to decode image.")

        img_format = (img.format or "").upper()
        if img_format not in ALLOWED_FORMATS:
            raise ValidationError(
                f"Unsupported image format '{img_format}'. Only JPG, PNG, and WEBP are accepted."
            )

        content_type = ALLOWED_FORMATS[img_format]
        ext = "jpg" if img_format == "JPEG" else img_format.lower()

        # 3. Handle color modes (convert CMYK/P/RGBA to RGB if JPEG)
        if img_format == "JPEG" and img.mode in ("RGBA", "P", "LA"):
            img = img.convert("RGB")
        elif img.mode not in ("RGB", "RGBA", "L"):
            img = img.convert("RGB")

        # 4. Enforce max dimension constraints (resize if oversized)
        if img.width > MAX_DIMENSION or img.height > MAX_DIMENSION:
            img.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.Resampling.LANCZOS)

        # 5. Strip all EXIF metadata (crucial for location/GPS privacy)
        # Pasting onto a fresh canvas drops all EXIF tags from byte stream
        clean_img = Image.new(img.mode, img.size)
        clean_img.paste(img)

        return clean_img, ext, content_type

    @classmethod
    def save_report_photo(
        cls,
        file_bytes: bytes,
        original_filename: str,
        report_id: uuid.UUID,
        photo_id: uuid.UUID,
    ) -> dict:
        """Process, sanitize, and persist image and its thumbnail.

        Supports persistent Cloudinary CDN in production and local filesystem in development.

        Returns:
            Dict matching ReportPhotograph column specifications including 'sanitized_image'.
        """
        # Validate, resize if needed, and strip EXIF
        clean_img, ext, content_type = cls.validate_and_sanitize_image(
            file_bytes, original_filename
        )

        backend = settings.STORAGE_BACKEND.lower().strip()

        # Production Cloudinary backend
        if backend == "cloudinary":
            cls.configure_cloudinary()
            try:
                import cloudinary.uploader
                import cloudinary.utils

                buf = io.BytesIO()
                save_fmt = "JPEG" if ext == "jpg" else ext.upper()
                clean_img.save(buf, format=save_fmt, quality=85)
                buf.seek(0)

                upload_result = cloudinary.uploader.upload(
                    buf,
                    folder=f"findnest/reports/{report_id}",
                    public_id=str(photo_id),
                    overwrite=True,
                    resource_type="image",
                    transformation=[{"width": 1920, "height": 1920, "crop": "limit"}],
                )

                public_id = upload_result.get("public_id", f"findnest/reports/{report_id}/{photo_id}")
                file_url = upload_result.get("secure_url", upload_result.get("url"))
                thumb_url, _ = cloudinary.utils.cloudinary_url(
                    public_id,
                    width=256,
                    height=256,
                    crop="fill",
                    gravity="auto",
                    format="webp",
                    secure=True,
                )

                return {
                    "file_path": public_id,
                    "file_url": file_url,
                    "thumbnail_url": thumb_url,
                    "content_type": content_type,
                    "file_size": upload_result.get("bytes", len(file_bytes)),
                    "sanitized_image": clean_img,
                }
            except ConfigurationError:
                raise
            except Exception as e:
                logger.error(f"Cloudinary upload failed: {e}", exc_info=True)
                raise StorageError(f"Cloudinary upload failed: {str(e)}")

        # Local development filesystem backend
        elif backend == "local":
            report_dir = cls.get_upload_base_dir() / "reports" / str(report_id)
            report_dir.mkdir(parents=True, exist_ok=True)

            safe_basename = re.sub(r"[^a-zA-Z0-9_\-\.]", "_", original_filename)
            stored_filename = f"{photo_id.hex}_{safe_basename[:40]}.{ext}"
            thumb_filename = f"thumb_{photo_id.hex}_{safe_basename[:40]}.{ext}"

            full_path = report_dir / stored_filename
            thumb_path = report_dir / thumb_filename

            save_fmt = "JPEG" if ext == "jpg" else ext.upper()

            # Save sanitized main image without EXIF
            clean_img.save(full_path, format=save_fmt, quality=88, optimize=True)

            # Generate and save thumbnail
            thumb_img = clean_img.copy()
            thumb_img.thumbnail(THUMBNAIL_SIZE, Image.Resampling.LANCZOS)
            thumb_img.save(thumb_path, format=save_fmt, quality=80, optimize=True)

            file_size = full_path.stat().st_size
            rel_path = f"reports/{report_id}/{stored_filename}"

            # Standard file URL served by authorized API endpoint
            file_url = f"/api/v1/reports/photos/{photo_id}/file"
            thumbnail_url = f"/api/v1/reports/photos/{photo_id}/thumbnail"

            return {
                "file_path": rel_path,
                "file_url": file_url,
                "thumbnail_url": thumbnail_url,
                "content_type": content_type,
                "file_size": file_size,
                "sanitized_image": clean_img,
            }

        else:
            raise ConfigurationError(
                f"Unsupported STORAGE_BACKEND '{settings.STORAGE_BACKEND}'. Must be 'local' or 'cloudinary'."
            )

    @classmethod
    def delete_photo_files(cls, file_path: str) -> None:
        """Safely delete stored photo and its thumbnail across Cloudinary and local disk."""
        if not file_path:
            return

        # 1. Cloudinary asset removal
        if (
            settings.STORAGE_BACKEND.lower() == "cloudinary"
            or file_path.startswith("findnest/")
        ):
            try:
                cls.configure_cloudinary()
                import cloudinary.uploader

                cloudinary.uploader.destroy(file_path, invalidate=True)
                logger.info(f"Successfully deleted Cloudinary asset {file_path}")
            except Exception as e:
                logger.warning(f"Failed to delete Cloudinary asset {file_path}: {e}")

        # 2. Local filesystem removal (if present)
        try:
            upload_base = cls.get_upload_base_dir()
            target = upload_base / file_path
            if target.exists() and target.is_file():
                target.unlink()

            # Attempt to delete corresponding thumbnail
            parent = target.parent
            thumb_name = f"thumb_{target.name}"
            thumb_target = parent / thumb_name
            if thumb_target.exists() and thumb_target.is_file():
                thumb_target.unlink()
        except Exception as e:
            logger.warning(f"Failed to delete local photo files for {file_path}: {e}")

    @classmethod
    def validate_private_evidence(
        cls, file_bytes: bytes, original_filename: str
    ) -> tuple[bytes, str, str, str]:
        """Validate and sanitize private claim evidence (EXIF-stripped image or PDF document).

        Returns:
            (sanitized_bytes, ext, content_type, resource_type)
        """
        if not file_bytes:
            raise ValidationError("Empty evidence file provided.")

        if len(file_bytes) > cls.get_max_file_bytes():
            raise ValidationError(
                f"Evidence file exceeds maximum allowed size of {settings.MAX_FILE_SIZE_MB}MB."
            )

        lower_name = (original_filename or "").lower().strip()
        if lower_name.endswith(".pdf") or file_bytes.startswith(b"%PDF-"):
            if not file_bytes.startswith(b"%PDF-"):
                raise ValidationError("Invalid PDF document header.")
            return file_bytes, "pdf", "application/pdf", "raw"

        clean_img, ext, content_type = cls.validate_and_sanitize_image(
            file_bytes, original_filename
        )
        buf = io.BytesIO()
        save_fmt = "JPEG" if ext == "jpg" else ext.upper()
        clean_img.save(buf, format=save_fmt, quality=88)
        return buf.getvalue(), ext, content_type, "image"

    @classmethod
    def save_private_evidence(
        cls,
        file_bytes: bytes,
        original_filename: str,
        claim_id: uuid.UUID,
        evidence_id: uuid.UUID,
    ) -> dict:
        """Persist private ownership-verification evidence without making it publicly reachable."""
        clean_bytes, ext, content_type, resource_type = cls.validate_private_evidence(
            file_bytes, original_filename
        )
        backend = settings.STORAGE_BACKEND.lower().strip()
        protected_api_url = f"/api/v1/claims/{claim_id}/evidence/{evidence_id}/file"

        if backend == "cloudinary":
            cls.configure_cloudinary()
            try:
                import cloudinary.uploader

                delivery_type = "private" if resource_type == "raw" else "authenticated"
                upload_kwargs: dict = {
                    "folder": f"findnest/private_evidence/{claim_id}",
                    "public_id": str(evidence_id),
                    "overwrite": True,
                    "resource_type": resource_type,
                    "type": delivery_type,
                    "access_mode": "authenticated",
                }
                if resource_type == "raw":
                    upload_kwargs["format"] = ext

                upload_result = cloudinary.uploader.upload(
                    io.BytesIO(clean_bytes),
                    **upload_kwargs,
                )
                public_id = upload_result.get(
                    "public_id", f"findnest/private_evidence/{claim_id}/{evidence_id}"
                )
                return {
                    "file_path": f"cloudinary:{resource_type}:{delivery_type}:{public_id}",
                    "file_url": protected_api_url,
                    "content_type": content_type,
                    "file_size": len(clean_bytes),
                }
            except ConfigurationError:
                raise
            except Exception as e:
                logger.error(f"Cloudinary private evidence upload failed: {e}", exc_info=True)
                raise StorageError(f"Private evidence upload failed: {str(e)}")

        elif backend == "local":
            claim_dir = cls.get_private_evidence_base_dir() / str(claim_id)
            claim_dir.mkdir(parents=True, exist_ok=True)
            safe_basename = re.sub(r"[^a-zA-Z0-9_\-\.]", "_", original_filename or "evidence")
            stored_filename = f"{evidence_id.hex}_{safe_basename[:40]}"
            if not stored_filename.lower().endswith(f".{ext}"):
                stored_filename = f"{stored_filename}.{ext}"
            full_path = claim_dir / stored_filename
            full_path.write_bytes(clean_bytes)
            rel_path = f"{claim_id}/{stored_filename}"
            return {
                "file_path": rel_path,
                "file_url": protected_api_url,
                "content_type": content_type,
                "file_size": len(clean_bytes),
            }

        raise ConfigurationError(
            f"Unsupported STORAGE_BACKEND '{settings.STORAGE_BACKEND}'. Must be 'local' or 'cloudinary'."
        )

    @classmethod
    def load_private_evidence_bytes(cls, file_path: str) -> tuple[bytes, str]:
        """Load private evidence bytes from isolated local directory or authenticated Cloudinary."""
        if not file_path:
            raise ValidationError("Evidence record does not have an attached file.")

        def _infer_mime(name: str) -> str:
            low = name.lower()
            if low.endswith(".png"):
                return "image/png"
            if low.endswith(".webp"):
                return "image/webp"
            if low.endswith(".pdf"):
                return "application/pdf"
            return "image/jpeg"

        if file_path.startswith("cloudinary:"):
            parts = file_path.split(":", 3)
            if len(parts) != 4:
                raise StorageError("Invalid Cloudinary private evidence reference.")
            _, resource_type, delivery_type, public_id = parts
            cls.configure_cloudinary()
            import urllib.request
            import cloudinary.utils

            if resource_type == "raw":
                signed_url = cloudinary.utils.private_download_url(
                    public_id,
                    "pdf",
                    resource_type="raw",
                    type=delivery_type,
                )
                media_type = "application/pdf"
            else:
                signed_url, _ = cloudinary.utils.cloudinary_url(
                    public_id,
                    resource_type=resource_type,
                    type=delivery_type,
                    sign_url=True,
                    secure=True,
                )
                media_type = "image/jpeg"

            with urllib.request.urlopen(signed_url, timeout=20) as resp:
                data = resp.read()
                content_type = resp.headers.get("Content-Type") or media_type
                return data, content_type

        base_dir = cls.get_private_evidence_base_dir().resolve()
        full_path = (base_dir / file_path).resolve()
        if not full_path.is_relative_to(base_dir):
            raise ValidationError("Invalid private evidence path.")
        if not full_path.exists() or not full_path.is_file():
            raise StorageError("Private evidence file not found on storage.")
        return full_path.read_bytes(), _infer_mime(full_path.name)

    @classmethod
    def delete_private_evidence_file(cls, file_path: str) -> None:
        """Best-effort deletion of a saved private evidence asset on rollback/cleanup."""
        if not file_path:
            return
        if file_path.startswith("cloudinary:"):
            parts = file_path.split(":", 3)
            if len(parts) != 4:
                return
            _, resource_type, delivery_type, public_id = parts
            try:
                cls.configure_cloudinary()
                import cloudinary.uploader

                cloudinary.uploader.destroy(
                    public_id,
                    resource_type=resource_type,
                    type=delivery_type,
                    invalidate=True,
                )
            except Exception as exc:
                logger.warning("Failed to delete Cloudinary private evidence %s: %s", public_id, exc)
            return

        try:
            base_dir = cls.get_private_evidence_base_dir().resolve()
            full_path = (base_dir / file_path).resolve()
            if full_path.is_relative_to(base_dir) and full_path.exists() and full_path.is_file():
                full_path.unlink()
        except Exception as exc:
            logger.warning("Failed to delete local private evidence %s: %s", file_path, exc)
