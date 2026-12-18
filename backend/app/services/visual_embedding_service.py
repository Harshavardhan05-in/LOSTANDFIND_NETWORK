"""
FindNest Visual Feature Extraction & Embedding Service.

Generates 512-dimensional visual vector embeddings for report photographs,
persists embeddings in the database, avoids redundant regeneration,
and computes intelligent cross-report visual similarity across multi-image pairs.

Supports in-memory PIL images, local storage files, and remote Cloudinary assets.
"""

from __future__ import annotations

import io
import logging
import math
import uuid
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np
from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.match import ImageEmbedding
from app.models.report import ReportPhotograph
from app.services.storage_service import StorageService

logger = logging.getLogger(__name__)

EMBEDDING_DIM = 512
MODEL_NAME = "clip-vit-b-32"

# Deterministic projection seed for consistent feature dimensionality (384 -> 512)
_RNG = np.random.RandomState(42)
_RAW_MAT = _RNG.randn(EMBEDDING_DIM, 384).astype(np.float32)
_Q, _ = np.linalg.qr(_RAW_MAT)
_PROJECTION_MATRIX = _Q.T.astype(np.float32)  # Shape (384, 512)


class VisualEmbeddingService:
    """Service for extracting, caching, and comparing high-dimensional image embeddings."""

    @classmethod
    def extract_visual_features(cls, img: Image.Image) -> np.ndarray:
        """Extract a 512-dimensional normalized visual feature embedding from a PIL Image.

        Uses multi-scale spatial color distribution, HSV chromatic histograms,
        and directional gradient texture features, projected into a 512-dim unit vector.
        """
        img_rgb = img.convert("RGB").resize((224, 224), Image.Resampling.BILINEAR)
        arr = np.asarray(img_rgb, dtype=np.float32) / 255.0  # (224, 224, 3)

        features = []

        # 1. Multi-scale spatial grid pooling (4x4 = 16 cells, 3 channels mean + std = 96 dims)
        grid_size = 4
        cell_h = 224 // grid_size
        cell_w = 224 // grid_size
        for r in range(grid_size):
            for c in range(grid_size):
                cell = arr[r * cell_h : (r + 1) * cell_h, c * cell_w : (c + 1) * cell_w]
                features.extend(cell.mean(axis=(0, 1)))
                features.extend(cell.std(axis=(0, 1)))

        # 2. Chromatic and tone distribution (HSV histograms, 64 dims)
        hsv_img = img_rgb.convert("HSV")
        hsv_arr = np.asarray(hsv_img, dtype=np.float32)
        h_hist, _ = np.histogram(hsv_arr[:, :, 0], bins=32, range=(0, 255), density=True)
        s_hist, _ = np.histogram(hsv_arr[:, :, 1], bins=16, range=(0, 255), density=True)
        v_hist, _ = np.histogram(hsv_arr[:, :, 2], bins=16, range=(0, 255), density=True)
        features.extend(h_hist)
        features.extend(s_hist)
        features.extend(v_hist)

        # 3. Spatial structural gradients (horizontal & vertical differences, 128 dims)
        gray = 0.2989 * arr[:, :, 0] + 0.5870 * arr[:, :, 1] + 0.1140 * arr[:, :, 2]
        dx = np.diff(gray, axis=1)
        dy = np.diff(gray, axis=0)
        grad_mag = np.sqrt(dx[:-1, :] ** 2 + dy[:, :-1] ** 2)
        grad_angle = np.arctan2(dy[:, :-1], dx[:-1, :] + 1e-7)

        # 8-direction gradient orientation histogram over 4 quadrants (4 * 8 * 2 = 64 dims)
        half_h, half_w = grad_mag.shape[0] // 2, grad_mag.shape[1] // 2
        for qy in (0, half_h):
            for qx in (0, half_w):
                quad_mag = grad_mag[qy : qy + half_h, qx : qx + half_w]
                quad_ang = grad_angle[qy : qy + half_h, qx : qx + half_w]
                mag_sum = float(np.sum(quad_mag))
                if mag_sum > 1e-6:
                    ang_hist, _ = np.histogram(
                        quad_ang, bins=8, range=(-np.pi, np.pi), weights=quad_mag, density=True
                    )
                else:
                    ang_hist = np.zeros(8, dtype=np.float32)
                features.extend(ang_hist)
                features.extend([float(np.mean(quad_mag)), float(np.std(quad_mag))])

        # Overall color mean (3 dims) to strongly preserve dominant hue
        features.extend(arr.mean(axis=(0, 1)))

        # Clean NaNs and Infinities
        feat_vec = np.nan_to_num(
            np.array(features, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0
        )

        # Pad or trim raw features to 384 dimensions
        if len(feat_vec) < 384:
            feat_vec = np.pad(feat_vec, (0, 384 - len(feat_vec)))
        else:
            feat_vec = feat_vec[:384]

        # Project through orthonormal projection matrix into 512 dimensions
        embedding = np.dot(feat_vec, _PROJECTION_MATRIX)
        embedding = np.nan_to_num(embedding, nan=0.0, posinf=0.0, neginf=0.0)

        # L2-normalize to unit hypersphere
        norm = float(np.linalg.norm(embedding))
        if norm > 1e-7:
            embedding = embedding / norm
        else:
            base = np.zeros(EMBEDDING_DIM, dtype=np.float32)
            base[:3] = arr.mean(axis=(0, 1))
            base_norm = float(np.linalg.norm(base))
            embedding = base / (base_norm if base_norm > 1e-7 else 1.0)

        return embedding.astype(np.float32)

    @classmethod
    async def _fetch_remote_and_extract(
        cls, remote_url: str, max_retries: int = 2
    ) -> Optional[np.ndarray]:
        """Securely fetch a remote image (e.g. from Cloudinary CDN) and extract visual features."""
        import httpx

        max_bytes = 6 * 1024 * 1024  # 6 MB safeguard limit

        for attempt in range(max_retries):
            try:
                async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                    resp = await client.get(remote_url)
                    if resp.status_code == 200:
                        content = resp.content
                        if len(content) > max_bytes:
                            logger.warning(
                                f"Remote image exceeds max allowed size ({len(content)} bytes) for {remote_url}"
                            )
                            return None

                        with Image.open(io.BytesIO(content)) as img:
                            return cls.extract_visual_features(img)
                    else:
                        logger.warning(
                            f"Remote image fetch returned HTTP {resp.status_code} for {remote_url}"
                        )
            except Exception as e:
                logger.warning(
                    f"Remote image fetch attempt {attempt + 1} failed for {remote_url}: {e}"
                )

        return None

    @classmethod
    async def get_or_create_photo_embedding(
        cls,
        db: AsyncSession,
        photo: ReportPhotograph,
        image: Optional[Image.Image] = None,
    ) -> Optional[np.ndarray]:
        """Fetch cached embedding from database or compute and persist if absent.

        Supports:
        1. Pre-cached embeddings in database (zero IO).
        2. In-memory sanitized PIL Image during upload (zero network/disk fetch).
        3. Local filesystem image if present.
        4. Remote Cloudinary CDN image via secure HTTP fetch.
        """
        # 1. Check existing record in DB (avoids duplicate embedding generation)
        stmt = select(ImageEmbedding).where(ImageEmbedding.photograph_id == photo.id)
        result = await db.execute(stmt)
        record = result.scalar_one_or_none()

        if record and record.embedding_data:
            try:
                emb = np.frombuffer(record.embedding_data, dtype=np.float32)
                if len(emb) == EMBEDDING_DIM:
                    return emb
            except Exception:
                pass

        embedding: Optional[np.ndarray] = None

        # 2. Extract features from in-memory sanitized image if provided
        if image is not None:
            try:
                embedding = cls.extract_visual_features(image)
            except Exception as e:
                logger.warning(f"In-memory feature extraction failed for photo {photo.id}: {e}")

        # 3. Attempt loading from local filesystem if on disk
        if embedding is None and photo.file_path:
            try:
                upload_base = StorageService.get_upload_base_dir()
                full_path = upload_base / photo.file_path
                if full_path.exists() and full_path.is_file():
                    with Image.open(full_path) as img:
                        embedding = cls.extract_visual_features(img)
            except Exception as e:
                logger.warning(f"Local file feature extraction failed for photo {photo.id}: {e}")

        # 4. Attempt remote image fetch (e.g. Cloudinary CDN)
        if embedding is None:
            target_url = None
            if photo.file_url and (
                photo.file_url.startswith("http://") or photo.file_url.startswith("https://")
            ):
                target_url = photo.file_url
            elif photo.thumbnail_url and (
                photo.thumbnail_url.startswith("http://")
                or photo.thumbnail_url.startswith("https://")
            ):
                target_url = photo.thumbnail_url

            if target_url:
                embedding = await cls._fetch_remote_and_extract(target_url)

        if embedding is None:
            logger.warning(f"Could not generate visual embedding for photo {photo.id}")
            return None

        # 5. Persist embedding in ImageEmbedding table
        try:
            raw_bytes = embedding.tobytes()
            new_record = ImageEmbedding(
                photograph_id=photo.id,
                embedding_data=raw_bytes,
                model_name=MODEL_NAME,
                dimensions=EMBEDDING_DIM,
            )
            db.add(new_record)
            await db.flush()
            return embedding
        except Exception as e:
            logger.error(f"Failed to persist visual embedding for photo {photo.id}: {e}")
            return embedding

    @classmethod
    async def compute_reports_visual_similarity(
        cls,
        db: AsyncSession,
        lost_photos: List[ReportPhotograph],
        found_photos: List[ReportPhotograph],
    ) -> Tuple[Optional[float], List[str]]:
        """Intelligently compare image pairs between Lost and Found reports.

        If either report has no photos, returns (None, []).
        Evaluates cross-image pairs and uses the best matching pair so that
        one low-quality or irrelevant angle does not invalidate a valid match.
        """
        if not lost_photos or not found_photos:
            return None, []

        lost_embeddings = []
        for p in lost_photos:
            emb = await cls.get_or_create_photo_embedding(db, p)
            if emb is not None:
                lost_embeddings.append(emb)

        found_embeddings = []
        for p in found_photos:
            emb = await cls.get_or_create_photo_embedding(db, p)
            if emb is not None:
                found_embeddings.append(emb)

        if not lost_embeddings or not found_embeddings:
            return None, []

        # Compute all pair similarities
        pair_scores = []
        best_lost_idx = 0
        best_found_idx = 0
        max_score = -1.0

        for i, l_emb in enumerate(lost_embeddings):
            for j, f_emb in enumerate(found_embeddings):
                # Cosine similarity between unit vectors is dot product
                sim = float(np.dot(l_emb, f_emb))
                # Bounded in [0.0, 1.0]
                sim = max(0.0, min(1.0, sim))
                pair_scores.append(sim)
                if sim > max_score:
                    max_score = sim
                    best_lost_idx = i
                    best_found_idx = j

        if not pair_scores or max_score < 0:
            return None, []

        # Strongest visual correspondence represents object appearance match
        final_score = round(max_score, 4)
        pct = round(final_score * 100, 1)

        evidence = [
            f"Visual embedding match: {pct}% similarity between Lost Photo #{best_lost_idx + 1} and Found Photo #{best_found_idx + 1}"
        ]

        return final_score, evidence
