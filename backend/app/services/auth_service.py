"""
FindNest Authentication Service.

Handles registration, credential validation, JWT token lifecycle,
password hashing, and account security.
"""

from __future__ import annotations

from datetime import datetime, timezone
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import ConflictError, NotFoundError, UnauthorizedError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    generate_secure_token,
    hash_password,
    verify_password,
    verify_refresh_token,
)
from app.models.user import AccountStatus, User, UserProfile, UserRole
from app.schemas.auth import RegisterRequest


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def authenticate_user(self, email: str, password: str) -> User:
        """Authenticate user by email and password."""
        stmt = select(User).where(User.email == email.lower().strip())
        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user or not user.password_hash:
            raise UnauthorizedError("Invalid email or password.")

        if not verify_password(password, user.password_hash):
            raise UnauthorizedError("Invalid email or password.")

        if user.status != AccountStatus.ACTIVE:
            raise UnauthorizedError(f"Account is currently {user.status.value}. Please contact support.")

        user.last_login = datetime.now(timezone.utc)
        await self.db.commit()
        return user

    async def register_user(self, payload: RegisterRequest) -> User:
        """Register a new individual user account."""
        email = payload.email.lower().strip()

        # Check existing user by email or phone
        stmt = select(User).where(User.email == email)
        result = await self.db.execute(stmt)
        if result.scalar_one_or_none():
            raise ConflictError("An account with this email address already exists.")

        clean_phone = payload.phone.strip() if payload.phone else None
        if clean_phone:
            phone_res = await self.db.execute(select(User).where(User.phone == clean_phone))
            if phone_res.scalar_one_or_none():
                raise ConflictError("An account with this phone number already exists.")

        # Create user
        new_user = User(
            email=email,
            password_hash=hash_password(payload.password),
            first_name=payload.first_name.strip(),
            last_name=payload.last_name.strip(),
            phone=clean_phone,
            role=UserRole.INDIVIDUAL,
            status=AccountStatus.ACTIVE,
            email_verified=False,
            phone_verified=False,
            must_change_password=False,
        )
        self.db.add(new_user)
        await self.db.flush()

        # Create associated profile
        profile = UserProfile(
            user_id=new_user.id,
            trust_score=100,
            total_recoveries=0,
        )
        self.db.add(profile)
        await self.db.commit()
        await self.db.refresh(new_user)
        return new_user

    async def create_tokens(self, user: User) -> dict:
        """Generate JWT access & refresh tokens bound to user.token_version."""
        tv = int(getattr(user, "token_version", 0) or 0)
        access_token = create_access_token(
            subject=str(user.id),
            extra_claims={"email": user.email, "role": user.role.value, "tv": tv},
        )
        refresh_token = create_refresh_token(subject=str(user.id), extra_claims={"tv": tv})

        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            "user_id": user.id,
            "email": user.email,
            "role": user.role,
            "must_change_password": user.must_change_password,
        }

    async def refresh_tokens(self, refresh_token: str) -> dict:
        """Issue new tokens using a valid refresh token."""
        payload = verify_refresh_token(refresh_token)
        if not payload or not payload.get("sub"):
            raise UnauthorizedError("Invalid or expired refresh token.")

        try:
            user_id = uuid.UUID(str(payload["sub"]))
        except (ValueError, TypeError):
            raise UnauthorizedError("Invalid or expired refresh token.")
        stmt = select(User).where(User.id == user_id)
        result = await self.db.execute(stmt)
        user = result.scalar_one_or_none()

        if not user or user.status != AccountStatus.ACTIVE:
            raise UnauthorizedError("User account is inactive or not found.")

        if int(payload.get("tv", 0)) != int(getattr(user, "token_version", 0) or 0):
            raise UnauthorizedError("Refresh token has been revoked.")

        return await self.create_tokens(user)
