"""
Health check integration tests.
"""

import io
import logging
import logging.config
import sys

import pytest
import uvicorn.config

from app.core.config import Settings
from app.main import configure_app_logging


@pytest.mark.asyncio
async def test_health_endpoint(client):
    """Verify health endpoint returns status healthy and security headers."""
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "FindNest"
    assert response.headers.get("X-Content-Type-Options") == "nosniff"
    assert response.headers.get("X-Frame-Options") == "DENY"


@pytest.mark.asyncio
async def test_root_endpoint(client):
    """Verify root endpoint returns brand metadata and status."""
    response = await client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "FindNest"
    assert "Lost something?" in data["tagline"]


def test_app_logging_emits_info_to_stderr_without_duplication(caplog):
    """Verify 'app' logger emits INFO+ messages once to stderr and preserves Uvicorn logging."""
    app_logger = configure_app_logging()
    # Repeated configuration calls must not attach duplicate handlers
    configure_app_logging()

    assert app_logger.level == logging.INFO
    assert len(app_logger.handlers) == 1
    handler = app_logger.handlers[0]
    assert isinstance(handler, logging.StreamHandler)
    assert handler.stream in (sys.stderr, sys.__stderr__)

    # Simulate Uvicorn logging config without touching the 'app' logger
    logging.config.dictConfig(uvicorn.config.LOGGING_CONFIG)
    assert logging.getLogger("uvicorn.access").level == logging.INFO
    assert logging.getLogger("uvicorn.error").level == logging.INFO

    buf = io.StringIO()
    old_stream = handler.setStream(buf)
    try:
        vis_logger = logging.getLogger("app.services.visual_embedding_service")
        assert vis_logger.getEffectiveLevel() == logging.INFO
        with caplog.at_level(logging.INFO, logger="app"):
            vis_logger.info("Initialized MobileCLIP ONNX session (test)")
    finally:
        handler.setStream(old_stream)

    output = buf.getvalue().strip().splitlines()
    assert len(output) == 1
    assert "[INFO] app.services.visual_embedding_service: Initialized MobileCLIP ONNX session (test)" in output[0]
    assert sum(1 for r in caplog.records if "Initialized MobileCLIP ONNX session (test)" in r.message) == 1


def test_app_env_accepts_environment_alias():
    """Verify APP_ENV resolves from either APP_ENV or ENVIRONMENT so health/security stay aligned."""
    valid_prod_secrets = {
        "SECRET_KEY": "test-only-production-secret-key-at-least-32-chars",
        "JWT_SECRET_KEY": "test-only-production-jwt-secret-key-at-least-32-chars",
        "INITIAL_ADMIN_PASSWORD": "StrongTestPassword!9",
    }
    s_env_only = Settings(_env_file=None, ENVIRONMENT="production", **valid_prod_secrets)
    assert s_env_only.APP_ENV == "production"

    s_app_env = Settings(
        _env_file=None, APP_ENV="staging", ENVIRONMENT="production", **valid_prod_secrets
    )
    assert s_app_env.APP_ENV == "staging"
