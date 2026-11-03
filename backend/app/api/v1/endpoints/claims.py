"""
FindNest Ownership Claims Endpoints.
"""

import math
import uuid
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User, UserRole
from app.schemas.claim import (
    ClaimCreate,
    ClaimEvidenceCreate,
    ClaimEvidenceResponse,
    ClaimResponse,
    ClaimUpdate,
)
from app.schemas.common import MessageResponse, PaginatedResponse
from app.services.claim_service import ClaimService

router = APIRouter()


@router.post("", response_model=ClaimResponse, status_code=status.HTTP_201_CREATED)
@router.post("/", response_model=ClaimResponse, status_code=status.HTTP_201_CREATED)
async def submit_claim(
    payload: ClaimCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Submit an ownership verification claim for a matched found item."""
    service = ClaimService(db)
    claim = await service.submit_claim(current_user.id, payload)
    return claim


@router.get("", response_model=PaginatedResponse[ClaimResponse])
@router.get("/", response_model=PaginatedResponse[ClaimResponse])
@router.get("/my", response_model=PaginatedResponse[ClaimResponse])
@router.get("/my-claims", response_model=PaginatedResponse[ClaimResponse])
async def list_user_claims(
    page: int = Query(1, ge=1),
    page_size: int | None = Query(None, ge=1, le=100),
    limit: int | None = Query(None, ge=1, le=100),
    all_claims: bool = Query(False, alias="all"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List ownership claims made by or against reports of the authenticated user, or all for staff."""
    size = limit or page_size or 20
    is_staff = (current_user.role in [UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN]) and all_claims
    service = ClaimService(db)
    items, total = await service.list_user_claims(
        user_id=current_user.id,
        page=page,
        page_size=size,
        is_staff=is_staff,
    )
    total_pages = math.ceil(total / size) if total > 0 else 0
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": size,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_prev": page > 1,
    }


@router.get("/{claim_id}", response_model=ClaimResponse)
async def get_claim(
    claim_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve claim details with verification questions, evidence, and status."""
    service = ClaimService(db)
    is_staff = current_user.role in [UserRole.SECURITY_OFFICER, UserRole.SUPER_ADMIN]
    return await service.get_claim_by_id(claim_id, current_user.id, is_staff=is_staff)


@router.patch("/{claim_id}/review", response_model=ClaimResponse)
@router.post("/{claim_id}/review", response_model=ClaimResponse)
async def review_claim(
    claim_id: uuid.UUID,
    payload: ClaimUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Security Officer or Admin decision on claim validity."""
    service = ClaimService(db)
    return await service.review_claim(claim_id, current_user, payload)
