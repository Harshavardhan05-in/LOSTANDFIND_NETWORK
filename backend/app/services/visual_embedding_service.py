"""
FindNest Visual Embedding & Similarity Service (MobileCLIP-S0 INT8 ONNX CPU).

Provides genuine neural image embeddings for Lost & Found photograph matching
and visual search using the MobileCLIP-S0 vision encoder exported to ONNX Runtime
CPU (Linear INT8, 512-dim L2-normalized vectors, zero recurring inference cost).
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import io
import json
import logging
from pathlib import Path
import threading
from typing import List, Optional, Tuple
import weakref

import httpx
import numpy as np
from fastapi.concurrency import run_in_threadpool
from PIL import Image
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.match import ImageEmbedding
from app.models.report import Report, ReportPhotograph, ReportStatus
from app.services.storage_service import StorageService

logger = logging.getLogger(__name__)

EMBEDDING_DIM = settings.VISUAL_EMBEDDING_DIM
MODEL_NAME = settings.VISUAL_MODEL_NAME
_BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent

_INTERPOLATION_MAP = {
    "bilinear": Image.Resampling.BILINEAR,
    "bicubic": Image.Resampling.BICUBIC,
    "nearest": Image.Resampling.NEAREST,
    "lanczos": Image.Resampling.LANCZOS,
}


class VisualEmbeddingService:
    """Thread-safe, memory-bounded MobileCLIP-S0 ONNX embedding service."""

    EMBEDDING_DIM = EMBEDDING_DIM
    MODEL_NAME = MODEL_NAME

    _session = None
    _input_name: Optional[str] = None
    _preprocess_cfg: Optional[dict] = None
    _session_lock = threading.Lock()
    _infer_lock = threading.Lock()
    _semaphore_lock = threading.Lock()
    _loop_semaphores: weakref.WeakKeyDictionary[
        asyncio.AbstractEventLoop, asyncio.Semaphore
    ] = weakref.WeakKeyDictionary()

    @classmethod
    def _resolve_asset_path(cls, configured_path: str) -> Path:
        p = Path(configured_path)
        return p if p.is_absolute() else (_BACKEND_ROOT / p)

    @classmethod
    def _validate_preprocess_config(cls, cfg: dict) -> dict:
        """Validate preprocessing_config.json values strictly rather than ignoring mismatches."""
        embed_dim = cfg.get("embed_dim", cls.EMBEDDING_DIM)
        if int(embed_dim) != cls.EMBEDDING_DIM:
            raise RuntimeError(
                f"Unsupported embed_dim={embed_dim} in visual preprocess config (expected {cls.EMBEDDING_DIM})"
            )

        prep = cfg.get("preprocessing")
        if not isinstance(prep, dict):
            raise RuntimeError("Missing 'preprocessing' block in visual preprocess config.")

        color_mode = str(prep.get("color_mode", "RGB")).upper()
        if color_mode != "RGB":
            raise RuntimeError(f"Unsupported color_mode '{color_mode}' in visual preprocess config.")

        interp = str(prep.get("interpolation", "bilinear")).lower()
        if interp not in _INTERPOLATION_MAP:
            raise RuntimeError(f"Unsupported interpolation '{interp}' in visual preprocess config.")

        short_edge = int(prep.get("resize_short_edge", 256))
        crop = prep.get("center_crop", [short_edge, short_edge])
        if (
            not isinstance(crop, (list, tuple))
            or len(crop) != 2
            or int(crop[0]) <= 0
            or int(crop[1]) <= 0
            or short_edge < max(int(crop[0]), int(crop[1]))
        ):
            raise RuntimeError(f"Invalid resize_short_edge={short_edge} / center_crop={crop}.")

        mean = prep.get("mean", [0.0, 0.0, 0.0])
        std = prep.get("std", [1.0, 1.0, 1.0])
        if (
            not isinstance(mean, (list, tuple))
            or len(mean) != 3
            or not isinstance(std, (list, tuple))
            or len(std) != 3
            or any(float(s) <= 0.0 for s in std)
        ):
            raise RuntimeError(f"Invalid normalization mean={mean} / std={std} in preprocess config.")

        layout = str(prep.get("layout", "NCHW")).upper()
        if layout != "NCHW":
            raise RuntimeError(f"Unsupported tensor layout '{layout}' in visual preprocess config.")

        return cfg

    @classmethod
    def _load_preprocess_config(cls) -> dict:
        if cls._preprocess_cfg is not None:
            return cls._preprocess_cfg

        cfg_path = cls._resolve_asset_path(settings.VISUAL_PREPROCESS_CONFIG_PATH)
        if cfg_path.exists() and cfg_path.is_file():
            with cfg_path.open("r", encoding="utf-8") as f:
                loaded = json.load(f)
            cls._preprocess_cfg = cls._validate_preprocess_config(loaded)
            return cls._preprocess_cfg

        default_cfg = {
            "embed_dim": cls.EMBEDDING_DIM,
            "onnx_input_name": "pixel_values",
            "preprocessing": {
                "color_mode": "RGB",
                "resize_short_edge": 256,
                "interpolation": "bilinear",
                "center_crop": [256, 256],
                "mean": [0.0, 0.0, 0.0],
                "std": [1.0, 1.0, 1.0],
                "layout": "NCHW",
            },
        }
        cls._preprocess_cfg = cls._validate_preprocess_config(default_cfg)
        return cls._preprocess_cfg

    @classmethod
    def _get_loop_semaphore(cls) -> asyncio.Semaphore:
        """Return an asyncio.Semaphore bound to the active running event loop."""
        loop = asyncio.get_running_loop()
        with cls._semaphore_lock:
            sem = cls._loop_semaphores.get(loop)
            if sem is None:
                sem = asyncio.Semaphore(1)
                cls._loop_semaphores[loop] = sem
            return sem

    @classmethod
    def _get_session(cls):
        """Lazily initialize a single Render-safe ONNX Runtime CPU InferenceSession."""
        if cls._session is not None:
            return cls._session, cls._input_name

        with cls._session_lock:
            if cls._session is not None:
                return cls._session, cls._input_name

            model_path = cls._resolve_asset_path(settings.VISUAL_MODEL_PATH)
            if not model_path.exists() or not model_path.is_file():
                raise RuntimeError(f"MobileCLIP ONNX model artifact missing at {model_path}")

            cls._load_preprocess_config()

            import onnxruntime as ort

            opts = ort.SessionOptions()
            opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            # Prioritize low peak RSS over memory arena reuse on 512MB Render containers
            opts.enable_cpu_mem_arena = False
            opts.enable_mem_pattern = False
            opts.intra_op_num_threads = 1
            opts.inter_op_num_threads = 1

            session = ort.InferenceSession(
                str(model_path),
                sess_options=opts,
                providers=["CPUExecutionProvider"],
            )
            cls._input_name = session.get_inputs()[0].name
            cls._session = session
            logger.info(
                "Initialized MobileCLIP ONNX session (%s, input=%s)",
                cls.MODEL_NAME,
                cls._input_name,
            )
            return cls._session, cls._input_name

    @classmethod
    def reset_session(cls) -> None:
        """Reset cached ONNX session, config, and loop semaphores safely."""
        with cls._session_lock:
            with cls._infer_lock:
                cls._session = None
                cls._input_name = None
                cls._preprocess_cfg = None
        with cls._semaphore_lock:
            cls._loop_semaphores.clear()

    @classmethod
    def preprocess_image(cls, img: Image.Image) -> np.ndarray:
        """Apply validated MobileCLIP-S0 preprocessing from preprocessing_config.json."""
        cfg = cls._load_preprocess_config()["preprocessing"]
        target_size = int(cfg["resize_short_edge"])
        crop_w, crop_h = int(cfg["center_crop"][0]), int(cfg["center_crop"][1])
        resample = _INTERPOLATION_MAP[str(cfg["interpolation"]).lower()]
        mean = np.asarray(cfg["mean"], dtype=np.float32).reshape(1, 1, 3)
        std = np.asarray(cfg["std"], dtype=np.float32).reshape(1, 1, 3)

        rgb_img = img.convert("RGB")
        w, h = rgb_img.size
        if w <= 0 or h <= 0:
            raise ValueError("Invalid image dimensions for visual embedding.")

        if w < h:
            new_w = target_size
            new_h = max(crop_h, int(round(h * (float(target_size) / w))))
        else:
            new_h = target_size
            new_w = max(crop_w, int(round(w * (float(target_size) / h))))

        resized = rgb_img.resize((new_w, new_h), resample)
        left = (new_w - crop_w) // 2
        top = (new_h - crop_h) // 2
        cropped = resized.crop((left, top, left + crop_w, top + crop_h))

        arr = np.asarray(cropped, dtype=np.float32) / 255.0
        arr = (arr - mean) / std
        nchw = np.transpose(arr, (2, 0, 1))[None, ...]
        return np.ascontiguousarray(nchw, dtype=np.float32)

    @classmethod
    def extract_visual_features(cls, img: Image.Image) -> np.ndarray:
        """Extract L2-normalized 512-dim MobileCLIP-S0 embedding synchronously."""
        session, input_name = cls._get_session()
        tensor = cls.preprocess_image(img)

        with cls._infer_lock:
            outputs = session.run(None, {input_name: tensor})

        emb = np.asarray(outputs[0][0], dtype=np.float32).reshape(-1)
        if emb.shape[0] != cls.EMBEDDING_DIM:
            raise RuntimeError(
                f"Unexpected visual embedding dim {emb.shape[0]} (expected {cls.EMBEDDING_DIM})"
            )

        if not np.all(np.isfinite(emb)):
            raise RuntimeError("MobileCLIP visual inference produced non-finite embedding values.")

        norm = float(np.linalg.norm(emb))
        if not np.isfinite(norm) or norm <= 1e-12:
            raise RuntimeError(
                f"MobileCLIP visual inference produced near-zero or invalid embedding norm ({norm})."
            )

        emb = (emb / norm).astype(np.float32)

        final_norm = float(np.linalg.norm(emb))
        if not np.all(np.isfinite(emb)) or not np.isfinite(final_norm) or abs(final_norm - 1.0) > 1e-4:
            raise RuntimeError(
                f"MobileCLIP visual inference produced invalid normalized embedding (norm={final_norm})."
            )

        logger.info(
            "MobileCLIP inference completed (model=%s, version=%s, dim=%d, norm=%.6f)",
            cls.MODEL_NAME,
            settings.AI_MODEL_VERSION,
            emb.shape[0],
            final_norm,
        )
        return emb

    @classmethod
    async def extract_visual_features_async(cls, img: Image.Image) -> Optional[np.ndarray]:
        """Run MobileCLIP inference off the event loop, serialized per active loop."""
        sem = cls._get_loop_semaphore()
        async with sem:
            try:
                return await run_in_threadpool(cls.extract_visual_features, img)
            except Exception as exc:
                logger.warning("MobileCLIP visual inference failed: %s", exc, exc_info=True)
                return None

    @classmethod
    def calibrate_similarity(cls, raw_cosine: float) -> float:
        """Calibrate raw MobileCLIP cosine similarity to [0.0, 1.0]."""
        floor = settings.VISUAL_SIMILARITY_FLOOR
        ceiling = settings.VISUAL_SIMILARITY_CEILING
        if ceiling <= floor:
            return max(0.0, min(1.0, float(raw_cosine)))
        if raw_cosine <= floor:
            return 0.0
        if raw_cosine >= ceiling:
            return 1.0
        return round((raw_cosine - floor) / (ceiling - floor), 4)

    @classmethod
    async def _fetch_remote_and_extract(
        cls,
        remote_url: str,
        retries: int = 2,
    ) -> Optional[np.ndarray]:
        """Fetch remote image bytes via async httpx and extract MobileCLIP features."""
        for attempt in range(retries):
            try:
                async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
                    resp = await client.get(remote_url)
                    if resp.status_code == 200 and resp.content:
                        with Image.open(io.BytesIO(resp.content)) as img:
                            img.load()
                            return await cls.extract_visual_features_async(img)
                    logger.warning(
                        "Remote image fetch returned HTTP %s for %s",
                        resp.status_code,
                        remote_url,
                    )
            except Exception as exc:
                logger.warning(
                    "Remote image fetch attempt %d failed for %s: %s",
                    attempt + 1,
                    remote_url,
                    exc,
                )
        return None

    @classmethod
    async def _load_local_and_extract(cls, full_path: Path) -> Optional[np.ndarray]:
        """Load image from local disk in threadpool and run MobileCLIP inference."""
        def _open_copy() -> Optional[Image.Image]:
            if not full_path.exists() or not full_path.is_file():
                return None
            with Image.open(full_path) as img:
                return img.convert("RGB")

        img_copy = await run_in_threadpool(_open_copy)
        if img_copy is None:
            return None
        return await cls.extract_visual_features_async(img_copy)

    @classmethod
    async def get_or_create_photo_embedding(
        cls,
        db: AsyncSession,
        photo: ReportPhotograph,
        image: Optional[Image.Image] = None,
        allow_compute: bool = True,
    ) -> Optional[np.ndarray]:
        """Fetch compatible cached embedding or compute/upsert safely using savepoints.

        Never returns or compares legacy/incompatible model_name embeddings.
        """
        stmt = select(ImageEmbedding).where(ImageEmbedding.photograph_id == photo.id)
        result = await db.execute(stmt)
        record = result.scalar_one_or_none()

        expected_bytes = cls.EMBEDDING_DIM * 4
        if (
            record
            and record.embedding_data
            and record.model_name == cls.MODEL_NAME
            and record.dimensions == cls.EMBEDDING_DIM
            and len(record.embedding_data) == expected_bytes
        ):
            try:
                emb = np.frombuffer(record.embedding_data, dtype=np.float32).copy()
                if len(emb) == cls.EMBEDDING_DIM and np.isfinite(emb).all():
                    return emb
            except Exception:
                pass
        elif record and record.model_name != cls.MODEL_NAME:
            logger.info(
                "Incompatible embedding model '%s' on photo %s; requires '%s'.",
                record.model_name,
                photo.id,
                cls.MODEL_NAME,
            )

        if not allow_compute:
            return None

        embedding: Optional[np.ndarray] = None

        if image is not None:
            embedding = await cls.extract_visual_features_async(image)

        if embedding is None and photo.file_path:
            try:
                upload_base = StorageService.get_upload_base_dir()
                full_path = upload_base / photo.file_path
                embedding = await cls._load_local_and_extract(full_path)
            except Exception as exc:
                logger.warning("Local file feature extraction failed for photo %s: %s", photo.id, exc)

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
            logger.warning("Could not generate visual embedding for photo %s", photo.id)
            return None

        # Persist inside a savepoint so concurrent IntegrityErrors never poison the outer session
        raw_bytes = embedding.astype(np.float32).tobytes()
        try:
            async with db.begin_nested():
                if record is not None:
                    record.embedding_data = raw_bytes
                    record.model_name = cls.MODEL_NAME
                    record.dimensions = cls.EMBEDDING_DIM
                    record.created_at = datetime.now(timezone.utc)
                else:
                    db.add(
                        ImageEmbedding(
                            photograph_id=photo.id,
                            embedding_data=raw_bytes,
                            model_name=cls.MODEL_NAME,
                            dimensions=cls.EMBEDDING_DIM,
                        )
                    )
                await db.flush()
            return embedding
        except IntegrityError:
            logger.info("Concurrent embedding insert resolved for photo %s", photo.id)
            existing_res = await db.execute(stmt)
            existing = existing_res.scalar_one_or_none()
            if existing and existing.model_name == cls.MODEL_NAME and existing.embedding_data:
                return np.frombuffer(existing.embedding_data, dtype=np.float32).copy()
            return embedding
        except Exception as exc:
            logger.error("Failed to persist visual embedding for photo %s: %s", photo.id, exc)
            return embedding

    @classmethod
    async def compute_reports_visual_similarity(
        cls,
        db: AsyncSession,
        lost_photos: List[ReportPhotograph],
        found_photos: List[ReportPhotograph],
        compute_budget: Optional[list[int]] = None,
    ) -> Tuple[Optional[float], List[str]]:
        """Compare compatible MobileCLIP embeddings across Lost & Found photo pairs.

        Args:
            compute_budget: Optional single-element mutable budget counter [remaining]
                bounding inline lazy migration / ONNX computation per HTTP request.
        """
        if not lost_photos or not found_photos:
            return None, []

        async def _load_embeddings(photos: List[ReportPhotograph]) -> list[np.ndarray]:
            embs = []
            for p in photos:
                # Try cache hit first without spending compute budget
                emb = await cls.get_or_create_photo_embedding(db, p, allow_compute=False)
                if emb is None and (compute_budget is None or compute_budget[0] > 0):
                    emb = await cls.get_or_create_photo_embedding(db, p, allow_compute=True)
                    if compute_budget is not None:
                        compute_budget[0] = max(0, compute_budget[0] - 1)
                if emb is not None:
                    embs.append(emb)
            return embs

        lost_embeddings = await _load_embeddings(lost_photos)
        found_embeddings = await _load_embeddings(found_photos)

        if not lost_embeddings or not found_embeddings:
            return None, []

        best_lost_idx = 0
        best_found_idx = 0
        max_calibrated = -1.0

        for i, l_emb in enumerate(lost_embeddings):
            for j, f_emb in enumerate(found_embeddings):
                raw_sim = float(np.dot(l_emb, f_emb))
                calibrated = cls.calibrate_similarity(raw_sim)
                if calibrated > max_calibrated:
                    max_calibrated = calibrated
                    best_lost_idx = i
                    best_found_idx = j

        if max_calibrated < 0:
            return None, []

        final_score = round(max_calibrated, 4)
        pct = round(final_score * 100, 1)
        evidence = [
            f"MobileCLIP visual match: {pct}% calibrated similarity between Lost Photo #{best_lost_idx + 1} and Found Photo #{best_found_idx + 1}"
        ]
        return final_score, evidence

    @classmethod
    async def backfill_incompatible_embeddings(
        cls,
        db: AsyncSession,
        batch_size: int = 25,
        max_items: Optional[int] = None,
    ) -> dict[str, int]:
        """Idempotently migrate missing or legacy-model embeddings for active reports."""
        stmt = (
            select(ReportPhotograph)
            .join(Report, ReportPhotograph.report_id == Report.id)
            .outerjoin(ImageEmbedding, ImageEmbedding.photograph_id == ReportPhotograph.id)
            .where(Report.status.in_([ReportStatus.ACTIVE, ReportStatus.SUBMITTED]))
            .where(
                or_(
                    ImageEmbedding.id.is_(None),
                    ImageEmbedding.model_name != cls.MODEL_NAME,
                    ImageEmbedding.dimensions != cls.EMBEDDING_DIM,
                )
            )
            .order_by(ReportPhotograph.created_at.asc())
        )
        if max_items is not None:
            stmt = stmt.limit(max_items)

        res = await db.execute(stmt)
        photos = list(res.scalars().all())
        stats = {"scanned": len(photos), "migrated": 0, "failed": 0}

        for idx, photo in enumerate(photos, start=1):
            emb = await cls.get_or_create_photo_embedding(db, photo, allow_compute=True)
            if emb is not None:
                stats["migrated"] += 1
            else:
                stats["failed"] += 1
            if idx % batch_size == 0:
                await db.commit()

        await db.commit()
        return stats
