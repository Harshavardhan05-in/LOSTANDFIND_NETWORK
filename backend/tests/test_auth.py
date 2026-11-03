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
