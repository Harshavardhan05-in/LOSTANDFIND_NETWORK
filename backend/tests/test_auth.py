"""
FindNest Authentication Integration Tests.
"""

import pytest


@pytest.mark.asyncio
async def test_register_and_login_flow(client):
    """Test full registration and login lifecycle."""
    # 1. Register new user
    register_payload = {
        "first_name": "Ravi",
        "last_name": "Teja",
        "email": "ravi.teja@example.com",
        "phone": "+919876543210",
        "password": "SecurePassword123!",
    }
    res = await client.post("/api/v1/auth/register", json=register_payload)
    assert res.status_code == 201
    user_data = res.json()
    assert user_data["email"] == "ravi.teja@example.com"
    assert user_data["role"] == "individual"

    # 2. Duplicate registration should fail with 409
    res_dup = await client.post("/api/v1/auth/register", json=register_payload)
    assert res_dup.status_code == 409

    # 3. Login with wrong password should fail with 401
    res_fail = await client.post(
        "/api/v1/auth/login",
        json={"email": "ravi.teja@example.com", "password": "WrongPassword!"},
    )
    assert res_fail.status_code == 401

    # 4. Login with correct password should succeed with JWT
    res_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "ravi.teja@example.com", "password": "SecurePassword123!"},
    )
    assert res_login.status_code == 200
    token_data = res_login.json()
    assert "access_token" in token_data
    assert "refresh_token" in token_data
    assert token_data["email"] == "ravi.teja@example.com"
    assert token_data["token_type"] == "bearer"

    # 5. Access protected route /users/me using bearer token
    access_token = token_data["access_token"]
    res_me = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert res_me.status_code == 200
    me_data = res_me.json()
    assert me_data["email"] == "ravi.teja@example.com"

    # 6. Test Refresh token flow
    refresh_token = token_data["refresh_token"]
    res_refresh = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert res_refresh.status_code == 200
    new_tokens = res_refresh.json()
    assert "access_token" in new_tokens


@pytest.mark.asyncio
async def test_bcrypt_72_byte_limit_validation(client):
    """Test that passwords exceeding 72 bytes are properly rejected without bcrypt crashing."""
    from app.core.security import (
        MAX_PASSWORD_BYTES,
        hash_password,
        validate_password_bytes,
        validate_password_strength,
        verify_password,
    )

    # 1. hash_password rejects passwords > 72 bytes with ValueError
    with pytest.raises(ValueError, match="cannot be longer than 72 bytes"):
        hash_password("a" * 73)

    # 2. hash_password rejects multi-byte unicode passwords exceeding 72 bytes
    with pytest.raises(ValueError, match="cannot be longer than 72 bytes"):
        hash_password("🔐" * 20)  # 20 emojis * 4 bytes = 80 bytes

    # 3. Exactly 72 bytes should succeed
    valid_72 = "a" * 70 + "!A"
    h72 = hash_password(valid_72)
    assert verify_password(valid_72, h72) is True

    # 4. verify_password with candidate > 72 bytes returns False safely without raising ValueError
    assert verify_password("a" * 80, h72) is False
    assert verify_password("🔐" * 25, h72) is False

    # 5. validate_password_strength flags > 72 bytes
    strength_errors = validate_password_strength("a" * 73 + "!A1")
    assert any("72 bytes" in err for err in strength_errors)

    # 6. API register rejects passwords > 72 bytes with 422 Unprocessable Entity
    res_reg_long = await client.post(
        "/api/v1/auth/register",
        json={
            "first_name": "Long",
            "last_name": "Pass",
            "email": "long.pass@example.com",
            "password": "A" * 70 + "1!extra_bytes_exceeding_72",
        },
    )
    assert res_reg_long.status_code == 422
    assert "72 bytes" in res_reg_long.text

    # 7. API login rejects passwords > 72 bytes with 422 Unprocessable Entity
    res_login_long = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "ravi.teja@example.com",
            "password": "A" * 80,
        },
    )
    assert res_login_long.status_code == 422
    assert "72 bytes" in res_login_long.text


@pytest.mark.asyncio
async def test_openapi_http_bearer_security_scheme_and_swagger_support(client):
    """Verify OpenAPI exposes HTTPBearer securitySchemes and marks protected routes."""
    res = await client.get("/openapi.json")
    assert res.status_code == 200
    spec = res.json()

    security_schemes = spec.get("components", {}).get("securitySchemes", {})
    assert "HTTPBearer" in security_schemes
    assert security_schemes["HTTPBearer"]["type"] == "http"
    assert security_schemes["HTTPBearer"]["scheme"] == "bearer"

    # Protected photo upload and deletion endpoints
    photo_post = spec["paths"]["/api/v1/reports/{report_id}/photos"]["post"]
    assert {"HTTPBearer": []} in photo_post.get("security", [])
    param_names = [p["name"].lower() for p in photo_post.get("parameters", [])]
    assert "authorization" not in param_names

    photo_delete = spec["paths"]["/api/v1/reports/{report_id}/photos/{photo_id}"]["delete"]
    assert {"HTTPBearer": []} in photo_delete.get("security", [])

    # Representative protected endpoints across routers
    protected_ops = [
        ("get", "/api/v1/users/me"),
        ("post", "/api/v1/reports/"),
        ("get", "/api/v1/matches/my"),
        ("get", "/api/v1/admin/stats"),
        ("get", "/api/v1/officer/cases"),
        ("post", "/api/v1/auth/logout"),
        ("post", "/api/v1/claims/"),
    ]
    for method, path in protected_ops:
        op = spec["paths"][path][method]
        assert {"HTTPBearer": []} in op.get("security", []), f"Missing HTTPBearer on {method.upper()} {path}"


@pytest.mark.asyncio
async def test_auth_missing_invalid_and_optional_bearer_behavior(client):
    """Verify missing/invalid credentials return 401 and optional auth works anonymously."""
    import uuid

    fake_report_id = uuid.uuid4()

    # 1. Missing credentials -> 401 with exact detail and WWW-Authenticate header
    res_no_auth_me = await client.get("/api/v1/users/me")
    assert res_no_auth_me.status_code == 401
    assert res_no_auth_me.json()["detail"] == "Could not validate credentials."
    assert res_no_auth_me.headers.get("www-authenticate") == "Bearer"

    res_no_auth_photos = await client.post(
        f"/api/v1/reports/{fake_report_id}/photos",
        files=[("files", ("test.jpg", b"abc", "image/jpeg"))],
    )
    assert res_no_auth_photos.status_code == 401
    assert res_no_auth_photos.json()["detail"] == "Could not validate credentials."

    # 2. Invalid Bearer token -> 401
    res_bad_bearer = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": "Bearer invalid.jwt.token"},
    )
    assert res_bad_bearer.status_code == 401
    assert res_bad_bearer.json()["detail"] == "Could not validate credentials."

    # 3. Non-Bearer scheme -> 401
    res_basic_scheme = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": "Basic dXNlcjpwYXNz"},
    )
    assert res_basic_scheme.status_code == 401
    assert res_basic_scheme.json()["detail"] == "Could not validate credentials."

    # 4. Optional authentication endpoint works without credentials
    res_opt = await client.get("/api/v1/search/text", params={"q": "laptop"})
    assert res_opt.status_code == 200
    assert "items" in res_opt.json()
