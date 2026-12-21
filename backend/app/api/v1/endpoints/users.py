"""
FindNest User Profile Endpoints.
"""

from __future__ import annotations

from decimal import Decimal
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.exceptions import ConflictError
from app.models.user import AccountStatus, User, UserProfile
from app.schemas.common import MessageResponse
from app.schemas.user import UserResponse, UserUpdateRequest

router = APIRouter()


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve full profile of authenticated user."""
    res = await db.execute(
        select(User)
        .options(selectinload(User.profile), selectinload(User.officer_profile))
        .where(User.id == current_user.id)
    )
    user = res.scalar_one_or_none()
    return user or current_user


@router.put("/me", response_model=UserResponse)
async def update_current_user_profile(
    payload: UserUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update profile information of authenticated user."""
    res = await db.execute(
        select(User)
        .options(selectinload(User.profile), selectinload(User.officer_profile))
        .where(User.id == current_user.id)
    )
    user = res.scalar_one_or_none() or current_user

    if payload.first_name:
        user.first_name = payload.first_name.strip()
    if payload.last_name:
        user.last_name = payload.last_name.strip()
    if payload.phone is not None:
        clean_phone = payload.phone.strip() if payload.phone.strip() else None
        if clean_phone != user.phone:
            if clean_phone:
                dup = await db.execute(
                    select(User).where(User.phone == clean_phone, User.id != user.id)
                )
                if dup.scalar_one_or_none():
                    raise ConflictError("Phone number is already registered to another account.")
            user.phone = clean_phone
            user.phone_verified = False
    if payload.avatar_url is not None:
        user.avatar_url = payload.avatar_url

    # User profile fields
    if not user.profile:
        user.profile = UserProfile(
            user_id=user.id,
            bio=payload.bio,
            address=payload.address,
            state=payload.state or "Telangana",
            district=payload.district or "Hyderabad",
            city=payload.city or "Hyderabad",
            trust_score=Decimal("100.00"),
        )
        db.add(user.profile)
    else:
        if payload.bio is not None:
            user.profile.bio = payload.bio
        if payload.address is not None:
            user.profile.address = payload.address
        if payload.state is not None:
            user.profile.state = payload.state
        if payload.district is not None:
            user.profile.district = payload.district
        if payload.city is not None:
            user.profile.city = payload.city

    await db.commit()
    await db.refresh(user)
    return user


@router.delete("/me", response_model=MessageResponse)
async def request_account_deletion(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Deactivate the authenticated user's account."""
    res = await db.execute(select(User).where(User.id == current_user.id))
    user = res.scalar_one_or_none() or current_user
    user.status = AccountStatus.DEACTIVATED
    await db.commit()
    return {"message": "Account deactivated successfully", "success": True}
