"""
FindNest Authentication Schemas.

Covers registration, login, token refresh, OTP verification, and password workflows.
"""

from __future__ import annotations

import uuid
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.user import UserRole


class LoginRequest(BaseModel):
    """User credential login request."""

    email: EmailStr
    password: str = Field(min_length=8)

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password cannot be longer than 72 bytes.")
        return v


class RegisterRequest(BaseModel):
    """New individual user registration request."""

    email: EmailStr
    password: str = Field(min_length=8, description="Must be at least 8 chars with mix of letters & numbers")
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    phone: str | None = Field(default=None, max_length=20)

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password cannot be longer than 72 bytes.")
        return v


class TokenResponse(BaseModel):
    """JWT bearer token pair."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user_id: uuid.UUID
    email: str
    role: UserRole
    must_change_password: bool = False

    model_config = ConfigDict(from_attributes=True)


class RefreshTokenRequest(BaseModel):
    """Token refresh payload."""

    refresh_token: str


class PasswordResetRequest(BaseModel):
    """Password reset initiation request."""

    email: EmailStr


class PasswordResetConfirm(BaseModel):
    """Password reset completion with token or OTP."""

    token: str
    new_password: str = Field(min_length=8)

    @field_validator("new_password")
    @classmethod
    def validate_new_password_bytes(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password cannot be longer than 72 bytes.")
        return v


class VerifyEmailRequest(BaseModel):
    """Email verification token submission."""

    token: str


class VerifyPhoneRequest(BaseModel):
    """Phone verification OTP submission."""

    phone: str
    otp: str = Field(min_length=6, max_length=6)


class ChangePasswordRequest(BaseModel):
    """Authenticated password rotation request."""

    current_password: str
    new_password: str = Field(min_length=8)

    @field_validator("current_password")
    @classmethod
    def validate_current_password_bytes(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password cannot be longer than 72 bytes.")
        return v

    @field_validator("new_password")
    @classmethod
    def validate_new_password_bytes(cls, v: str) -> str:
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password cannot be longer than 72 bytes.")
        return v
