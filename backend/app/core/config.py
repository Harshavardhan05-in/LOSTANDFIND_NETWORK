"""
FindNest Configuration Module.

Loads application settings from environment variables and .env file
using pydantic-settings.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Annotated, Any

from pydantic import AliasChoices, Field, field_validator, model_validator
try:
    from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
except ImportError:
    from pydantic_settings import BaseSettings, SettingsConfigDict
    NoDecode = Any


# Project roots
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent


# Known placeholder/default secrets that must never be used in production.
_INSECURE_SECRET_KEYS: frozenset[str] = frozenset({
    "",
    "change-me-in-production-super-secret-key",
})
_INSECURE_JWT_SECRET_KEYS: frozenset[str] = frozenset({
    "",
    "jwt-super-secret-key-change-me",
})
_INSECURE_ADMIN_PASSWORDS: frozenset[str] = frozenset({
    "",
    "Admin@1234",
    "CHANGE_ME_IMMEDIATELY",
})


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=(
            str(BACKEND_ROOT / ".env"),
            str(PROJECT_ROOT / ".env"),
            ".env",
            "backend/.env",
        ),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────────────────
    APP_NAME: str = "FindNest"
    APP_VERSION: str = "1.0.0"
    APP_DESCRIPTION: str = "Lost & Found Recovery Network"
    DEBUG: bool = False
    ENVIRONMENT: str = "development"  # development | staging | production
    APP_ENV: str = Field(
        default="development",
        validation_alias=AliasChoices("APP_ENV", "ENVIRONMENT"),
    )
    SECRET_KEY: str = "change-me-in-production-super-secret-key"

    # ── Database ─────────────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://findnest:findnest_dev@localhost:5432/findnest"
    DATABASE_SYNC_URL: str = "postgresql+psycopg2://findnest:findnest_dev@localhost:5432/findnest"
    DATABASE_URL_SYNC: str = "postgresql://findnest:findnest_dev@localhost:5432/findnest"
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT: int = 30
    DB_ECHO: bool = False

    # ── Redis ────────────────────────────────────────────────────────────
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_CACHE_TTL: int = 3600

    # ── JWT / Auth ───────────────────────────────────────────────────────
    JWT_SECRET_KEY: str = "jwt-super-secret-key-change-me"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ── Admin Bootstrap ──────────────────────────────────────────────────
    # Note: bootstrap.py reads INITIAL_ADMIN_EMAIL / INITIAL_ADMIN_PASSWORD.
    # ADMIN_EMAIL / ADMIN_PASSWORD are kept only for backward compatibility with older configs.
    ADMIN_EMAIL: str = "gurunathkamashwith@gmail.com"
    ADMIN_PASSWORD: str = "Admin@1234"
    INITIAL_ADMIN_EMAIL: str = "gurunathkamashwith@gmail.com"
    INITIAL_ADMIN_PASSWORD: str = "Admin@1234"
    ADMIN_FIRST_NAME: str = "Super"
    ADMIN_LAST_NAME: str = "Admin"

    # ── SMTP / Email ─────────────────────────────────────────────────────
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@findnest.com"
    SMTP_FROM_NAME: str = "FindNest"
    SMTP_TLS: bool = True
    SMTP_SSL: bool = False

    # ── Storage ──────────────────────────────────────────────────────────
    STORAGE_BACKEND: str = "local"  # local | s3 | cloudinary
    UPLOAD_DIR: str = "uploads"
    MAX_FILE_SIZE_MB: int = Field(
        default=5,
        validation_alias=AliasChoices("MAX_FILE_SIZE_MB", "MAX_UPLOAD_SIZE_MB"),
    )
    ALLOWED_IMAGE_TYPES: list[str] = [
        "image/jpeg",
        "image/png",
        "image/webp",
    ]
    MAX_PHOTOS_PER_REPORT: int = 5

    # ── Cloudinary (optional) ────────────────────────────────────────────
    CLOUDINARY_CLOUD_NAME: str = ""
    CLOUDINARY_API_KEY: str = ""
    CLOUDINARY_API_SECRET: str = ""

    # ── Razorpay ─────────────────────────────────────────────────────────
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_WEBHOOK_SECRET: str = ""

    # ── AI / Matching Weights ────────────────────────────────────────────
    AI_IMAGE_WEIGHT: float = 0.45
    AI_TEXT_WEIGHT: float = 0.35
    AI_LOCATION_WEIGHT: float = 0.12
    AI_TIME_WEIGHT: float = 0.08
    AI_MIN_CONFIDENCE: float = 0.40
    AI_MODEL_VERSION: str = "v2.0-mobileclip-s0"

    # ── Visual Embedding (MobileCLIP-S0 ONNX CPU) ────────────────────────
    VISUAL_MODEL_NAME: str = "mobileclip-s0-vision-int8-linear"
    VISUAL_MODEL_PATH: str = "models/mobileclip_s0_vision_int8_linear.onnx"
    VISUAL_PREPROCESS_CONFIG_PATH: str = "models/preprocessing_config.json"
    VISUAL_EMBEDDING_DIM: int = 512
    VISUAL_SIMILARITY_FLOOR: float = 0.18
    VISUAL_SIMILARITY_CEILING: float = 0.85
    VISUAL_SEARCH_MIN_SIMILARITY: float = 0.25
    VISUAL_LAZY_MIGRATION_LIMIT_PER_REQUEST: int = 5

    # ── Rate Limiting ────────────────────────────────────────────────────
    RATE_LIMIT_PER_MINUTE: int = 60
    RATE_LIMIT_PER_HOUR: int = 600

    # ── CORS ─────────────────────────────────────────────────────────────
    CORS_ORIGINS: Annotated[list[str], NoDecode] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "https://findnest-kappa.vercel.app",
    ]
    CORS_ALLOW_CREDENTIALS: bool = True
    CORS_ALLOW_METHODS: list[str] = ["*"]
    CORS_ALLOW_HEADERS: list[str] = ["*"]

    # ── OTP ──────────────────────────────────────────────────────────────
    OTP_EXPIRE_MINUTES: int = 10
    OTP_LENGTH: int = 6
    OTP_MAX_ATTEMPTS: int = 5

    # ── Reports ──────────────────────────────────────────────────────────
    REPORT_DEFAULT_EXPIRY_DAYS: int = 90
    MAX_REPORTS_PER_USER: int = 20
    MAX_ACTIVE_REPORTS: int = 10

    # ── Pagination ───────────────────────────────────────────────────────
    DEFAULT_PAGE_SIZE: int = 20
    MAX_PAGE_SIZE: int = 100

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: Any) -> list[str]:
        """Parse CORS origins from JSON array, comma-separated string, or list, stripping slashes and whitespace."""
        def _clean(origin: Any) -> str:
            s = str(origin).strip()
            return s.rstrip("/") if s else ""

        if isinstance(v, str):
            v = v.strip()
            if not v:
                return []
            if v.startswith("[") and v.endswith("]"):
                try:
                    parsed = json.loads(v)
                    if isinstance(parsed, list):
                        return [_clean(o) for o in parsed if _clean(o)]
                except (json.JSONDecodeError, ValueError):
                    pass
            return [_clean(o) for o in v.split(",") if _clean(o)]
        elif isinstance(v, (list, tuple, set)):
            return [_clean(o) for o in v if _clean(o)]
        return v

    @field_validator("ALLOWED_IMAGE_TYPES", mode="before")
    @classmethod
    def parse_allowed_image_types(cls, v: Any) -> list[str]:
        """Parse allowed image types from comma-separated string or list."""
        if isinstance(v, str):
            return [t.strip() for t in v.split(",") if t.strip()]
        return v

    @property
    def is_production(self) -> bool:
        """Return True when either APP_ENV or ENVIRONMENT indicates production."""
        return (
            (self.APP_ENV or "").strip().lower() == "production"
            or (self.ENVIRONMENT or "").strip().lower() == "production"
        )

    @model_validator(mode="after")
    def validate_production_secrets(self) -> Settings:
        """Reject missing, weak, or default secrets when running in production (never prints values)."""
        if not self.is_production:
            return self

        problems: list[str] = []
        secret_key = (self.SECRET_KEY or "").strip()
        if secret_key in _INSECURE_SECRET_KEYS or len(secret_key) < 32:
            problems.append("SECRET_KEY (must be a non-default secret of at least 32 characters)")

        jwt_secret = (self.JWT_SECRET_KEY or "").strip()
        if jwt_secret in _INSECURE_JWT_SECRET_KEYS or len(jwt_secret) < 32:
            problems.append("JWT_SECRET_KEY (must be a non-default secret of at least 32 characters)")

        init_admin_pw = (self.INITIAL_ADMIN_PASSWORD or "").strip()
        if init_admin_pw in _INSECURE_ADMIN_PASSWORDS or len(init_admin_pw) < 8:
            problems.append(
                "INITIAL_ADMIN_PASSWORD (must be a non-default password of at least 8 characters)"
            )

        if problems:
            raise ValueError(
                "Insecure or missing production configuration: " + "; ".join(problems)
            )
        return self


# Singleton settings instance
settings = Settings()
