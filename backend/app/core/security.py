"""
FindNest Security Module.

Provides password hashing, JWT token creation/verification,
OTP generation, and password strength validation.
"""

from __future__ import annotations

import secrets
import string
from datetime import UTC, datetime, timedelta
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

# ── Password Hashing ────────────────────────────────────────────────────
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

MAX_PASSWORD_BYTES = 72
MIN_PASSWORD_LENGTH = 8


def validate_password_bytes(password: str) -> None:
    """Validate that password UTF-8 byte length does not exceed bcrypt's 72-byte limit.

    Args:
        password: The plaintext password string.

    Raises:
        TypeError: If password is not a string.
        ValueError: If password UTF-8 byte length exceeds 72 bytes.
    """
    if not isinstance(password, str):
        raise TypeError("Password must be a string.")
    encoded = password.encode("utf-8")
    if len(encoded) > MAX_PASSWORD_BYTES:
        raise ValueError(
            f"Password cannot be longer than {MAX_PASSWORD_BYTES} bytes "
            f"(currently {len(encoded)} bytes)."
        )


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt.

    Enforces that password byte length does not exceed 72 UTF-8 bytes.
    Never silently truncates passwords.

    Args:
        password: The plaintext password string.

    Returns:
        The bcrypt password hash string.

    Raises:
        ValueError: If password exceeds 72 UTF-8 bytes.
    """
    validate_password_bytes(password)
    return pwd_context.hash(password)


get_password_hash = hash_password


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a hashed password.

    Validates password byte length before bcrypt verification.
    If plain_password exceeds 72 UTF-8 bytes, returns False immediately
    without invoking bcrypt, preventing ValueError exceptions and denial-of-service.
    Never silently truncates passwords.

    Args:
        plain_password: The plaintext password to test.
        hashed_password: The stored bcrypt hash.

    Returns:
        True if the password matches the hash, False otherwise.
    """
    if not plain_password or not hashed_password:
        return False
    if not isinstance(plain_password, str) or not isinstance(hashed_password, str):
        return False
    if len(plain_password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        return False
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except (ValueError, TypeError):
        return False


# ── JWT Tokens ───────────────────────────────────────────────────────────

def create_access_token(
    subject: str,
    extra_claims: dict[str, Any] | None = None,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a JWT access token.

    Args:
        subject: The token subject (typically user ID as string).
        extra_claims: Additional claims to include in the token payload.
        expires_delta: Custom expiration time. Defaults to settings value.

    Returns:
        Encoded JWT string.
    """
    if expires_delta is None:
        expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)

    now = datetime.now(UTC)
    expire = now + expires_delta

    to_encode: dict[str, Any] = {
        "sub": str(subject),
        "iat": now,
        "exp": expire,
        "type": "access",
    }
    if extra_claims:
        to_encode.update(extra_claims)

    return jwt.encode(
        to_encode,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def create_refresh_token(
    subject: str,
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Create a JWT refresh token.

    Args:
        subject: The token subject (typically user ID as string).
        expires_delta: Custom expiration time. Defaults to settings value.
        extra_claims: Optional additional claims to embed (e.g. token_version).

    Returns:
        Encoded JWT string.
    """
    if expires_delta is None:
        expires_delta = timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    now = datetime.now(UTC)
    expire = now + expires_delta

    to_encode: dict[str, Any] = {
        "sub": str(subject),
        "iat": now,
        "exp": expire,
        "type": "refresh",
    }
    if extra_claims:
        to_encode.update(extra_claims)

    return jwt.encode(
        to_encode,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def decode_token(token: str) -> dict[str, Any]:
    """Decode and verify a JWT token.

    Args:
        token: The encoded JWT string.

    Returns:
        Dictionary of decoded token claims.

    Raises:
        JWTError: If the token is invalid or expired.
    """
    return jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        algorithms=[settings.JWT_ALGORITHM],
    )


def verify_access_token(token: str) -> dict[str, Any] | None:
    """Verify an access token and return its payload, or None if invalid.

    Args:
        token: The encoded JWT string.

    Returns:
        Decoded payload dictionary, or None if token is invalid/expired.
    """
    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            return None
        if payload.get("sub") is None:
            return None
        return payload
    except JWTError:
        return None


def verify_refresh_token(token: str) -> dict[str, Any] | None:
    """Verify a refresh token and return its payload, or None if invalid.

    Args:
        token: The encoded JWT string.

    Returns:
        Decoded payload dictionary, or None if token is invalid/expired.
    """
    try:
        payload = decode_token(token)
        if payload.get("type") != "refresh":
            return None
        if payload.get("sub") is None:
            return None
        return payload
    except JWTError:
        return None


# ── OTP Generation ───────────────────────────────────────────────────────

def generate_otp(length: int | None = None) -> str:
    """Generate a numeric OTP of specified length.

    Args:
        length: Number of digits. Defaults to settings.OTP_LENGTH.

    Returns:
        A string of random digits.
    """
    if length is None:
        length = settings.OTP_LENGTH
    return "".join(secrets.choice(string.digits) for _ in range(length))


def generate_secure_token(length: int = 32) -> str:
    """Generate a cryptographically secure URL-safe token.

    Args:
        length: Number of bytes of randomness. Defaults to 32.

    Returns:
        URL-safe token string.
    """
    return secrets.token_urlsafe(length)


# ── Password Strength Validation ─────────────────────────────────────────

def validate_password_strength(password: str) -> list[str]:
    """Validate password strength and return a list of issues.

    Rules:
        - Minimum 8 characters
        - Maximum 72 UTF-8 bytes (bcrypt limit)
        - At least one uppercase letter
        - At least one lowercase letter
        - At least one digit
        - At least one special character

    Args:
        password: The password to validate.

    Returns:
        List of validation error messages. Empty list means the password is strong.
    """
    errors: list[str] = []

    if len(password) < MIN_PASSWORD_LENGTH:
        errors.append(f"Password must be at least {MIN_PASSWORD_LENGTH} characters long.")
    if len(password.encode("utf-8")) > MAX_PASSWORD_BYTES:
        errors.append(f"Password cannot be longer than {MAX_PASSWORD_BYTES} bytes.")
    if not any(c.isupper() for c in password):
        errors.append("Password must contain at least one uppercase letter.")
    if not any(c.islower() for c in password):
        errors.append("Password must contain at least one lowercase letter.")
    if not any(c.isdigit() for c in password):
        errors.append("Password must contain at least one digit.")
    if not any(c in "!@#$%^&*()_+-=[]{}|;:',.<>?/`~" for c in password):
        errors.append("Password must contain at least one special character.")

    return errors
