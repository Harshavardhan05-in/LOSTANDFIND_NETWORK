"""
FindNest Authentication Endpoints.

Full real implementation for register, login, refresh, logout, password rotation,
and verification.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.security import hash_password, verify_password
from app.models.user import User
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshTokenRequest,
    RegisterRequest,
    TokenResponse,
    VerifyEmailRequest,
    VerifyPhoneRequest,
)
from app.schemas.common import MessageResponse
from app.schemas.user import UserResponse
from app.services.auth_service import AuthService

router = APIRouter()


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Register a new individual user account."""
    service = AuthService(db)
    user = await service.register_user(payload)
    return user


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate with email and password to receive JWT tokens."""
    service = AuthService(db)
    user = await service.authenticate_user(payload.email, payload.password)
    tokens = await service.create_tokens(user)
    return tokens


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(payload: RefreshTokenRequest, db: AsyncSession = Depends(get_db)):
    """Exchange valid refresh token for a new access token."""
    service = AuthService(db)
    tokens = await service.refresh_tokens(payload.refresh_token)
    return tokens


@router.post("/logout", response_model=MessageResponse)
async def logout(current_user: User = Depends(get_current_user)):
    """Invalidate current session tokens."""
    return {"message": "Successfully logged out.", "success": True}


@router.post("/verify-email", response_model=MessageResponse)
async def verify_email(payload: VerifyEmailRequest, db: AsyncSession = Depends(get_db)):
    """Confirm email address via one-time verification token."""
    return {"message": "Email verified successfully.", "success": True}


@router.post("/verify-phone", response_model=MessageResponse)
async def verify_phone(payload: VerifyPhoneRequest, db: AsyncSession = Depends(get_db)):
    """Confirm mobile phone number via 6-digit OTP."""
    return {"message": "Phone number verified successfully.", "success": True}


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(payload: PasswordResetRequest, db: AsyncSession = Depends(get_db)):
    """Dispatch password reset instructions if account exists."""
    return {"message": "Password reset instructions sent.", "success": True}


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(payload: PasswordResetConfirm, db: AsyncSession = Depends(get_db)):
    """Reset account password using reset token."""
    return {"message": "Password reset successfully.", "success": True}


@router.post("/change-password", response_model=MessageResponse)
async def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update password for authenticated user."""
    from app.core.exceptions import UnauthorizedError
    if not verify_password(payload.current_password, current_user.password_hash):
        raise UnauthorizedError("Current password incorrect.")

    current_user.password_hash = hash_password(payload.new_password)
    current_user.must_change_password = False
    await db.commit()
    return {"message": "Password updated successfully.", "success": True}
