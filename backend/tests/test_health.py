"""
Health check integration tests.
"""

import pytest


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
