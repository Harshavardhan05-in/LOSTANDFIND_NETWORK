"""
FindNest API Main Application.

Production-grade Lost & Found Recovery Network API service.
"""

import logging
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.services.storage_service import StorageService


def configure_app_logging() -> logging.Logger:
    """Configure the 'app' parent logger to emit INFO+ records to stderr once."""
    app_logger = logging.getLogger("app")
    app_logger.setLevel(logging.INFO)
    if not app_logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setLevel(logging.INFO)
        handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
        app_logger.addHandler(handler)
    return app_logger


configure_app_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifespan events."""
    # Startup: Initialize DB pools, verify connections
    yield
    # Shutdown: Close DB connections, clean up resources


app = FastAPI(
    title=settings.APP_NAME,
    description="Intelligent Lost & Found Recovery Network API connecting individuals, security officers, and organizations across Telangana, Andhra Pradesh, and India.",
    version=settings.APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Exception handlers
register_exception_handlers(app)

@app.middleware("http")
async def add_security_headers(request, call_next):
    """Add standard HTTP security hardening headers to all responses."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


# CORS Middleware (registered after HTTP middleware so it executes outermost)
origins = [origin for origin in settings.CORS_ORIGINS if origin] if isinstance(settings.CORS_ORIGINS, list) else []
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
    allow_methods=settings.CORS_ALLOW_METHODS,
    allow_headers=settings.CORS_ALLOW_HEADERS,
)

# Mount uploads static directory only when local storage backend is active
if settings.STORAGE_BACKEND.lower() == "local":
    upload_dir = StorageService.get_upload_base_dir()
    app.mount("/uploads", StaticFiles(directory=str(upload_dir)), name="uploads")

# Include v1 Router
app.include_router(api_router, prefix="/api/v1")


@app.get("/", tags=["Root"])
async def root():
    """Root entrypoint providing service status."""
    return {
        "name": settings.APP_NAME,
        "tagline": "Lost something? Find your way back.",
        "version": settings.APP_VERSION,
        "status": "online",
        "docs": "/docs",
    }
