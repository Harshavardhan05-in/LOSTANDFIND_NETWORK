"""
FindNest Super Admin Bootstrap Script.

Idempotently creates or updates the initial Super Admin account using
environment variables INITIAL_ADMIN_EMAIL and INITIAL_ADMIN_PASSWORD.
Enforces password hashing, flags mandatory password rotation on first login,
and prevents duplicate account creation.
"""

import asyncio
import sys
from sqlalchemy import select

from app.core.config import settings
from app.core.database import async_engine, async_session_factory
from app.core.security import get_password_hash, validate_password_bytes
from app.models import Base
from app.models.user import AccountStatus, User, UserProfile, UserRole


async def bootstrap_super_admin() -> None:
    """Bootstrap the initial Super Admin account idempotently."""
    email = settings.INITIAL_ADMIN_EMAIL
    password = settings.INITIAL_ADMIN_PASSWORD

    if not email or not password or password == "CHANGE_ME_IMMEDIATELY":
        print("[WARNING] INITIAL_ADMIN_EMAIL or INITIAL_ADMIN_PASSWORD not properly configured in .env.")
        print("[INFO] Skipping Super Admin bootstrap.")
        return

    # Ensure tables exist in database
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_factory() as session:
        # Check if user already exists
        result = await session.execute(select(User).where(User.email == email))
        existing_user = result.scalar_one_or_none()

        if existing_user:
            print(f"[INFO] Super Admin account '{email}' already exists. Ensuring correct role & privileges.")
            existing_user.role = UserRole.SUPER_ADMIN
            existing_user.status = AccountStatus.ACTIVE
            existing_user.email_verified = True
            await session.commit()
            print(f"[SUCCESS] Super Admin account '{email}' verified and active.")
            return

        # Validate password byte length before creating new super admin (never truncate)
        try:
            validate_password_bytes(password)
        except ValueError as err:
            print(f"[ERROR] INITIAL_ADMIN_PASSWORD exceeds limit: {err}", file=sys.stderr)
            raise

        # Create new super admin
        hashed_password = get_password_hash(password)
        admin_user = User(
            email=email,
            password_hash=hashed_password,
            first_name="Super",
            last_name="Admin",
            role=UserRole.SUPER_ADMIN,
            status=AccountStatus.ACTIVE,
            email_verified=True,
            phone_verified=False,
            must_change_password=True,  # Mandatory rotation on first login
        )
        session.add(admin_user)
        await session.flush()

        # Create profile
        admin_profile = UserProfile(
            user_id=admin_user.id,
            bio="FindNest System Super Administrator",
            state="Telangana",
            district="Hyderabad",
            city="Hyderabad",
            trust_score=100,
        )
        session.add(admin_profile)
        await session.commit()
        print(f"[SUCCESS] Super Admin account created successfully for '{email}'.")
        print("[NOTE] Initial login will require mandatory password rotation.")


if __name__ == "__main__":
    try:
        asyncio.run(bootstrap_super_admin())
    except Exception as e:
        print(f"[ERROR] Failed to bootstrap super admin: {e}", file=sys.stderr)
        sys.exit(1)
