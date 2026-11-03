"""
FindNest AI Matches Endpoints.
"""

import math
import uuid
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.match import MatchResponse
from app.services.match_service import MatchService

router = APIRouter()


@router.get("", response_model=PaginatedResponse[MatchResponse])
@router.get("/", response_model=PaginatedResponse[MatchResponse])
@router.get("/my", response_model=PaginatedResponse[MatchResponse])
@router.get("/my-matches", response_model=PaginatedResponse[MatchResponse])
async def list_ai_matches(
    report_id: uuid.UUID | None = None,
    min_confidence: float = Query(0.40, ge=0.0, le=1.0),
    page: int = Query(1, ge=1),
    page_size: int | None = Query(None, ge=1, le=100),
    limit: int | None = Query(None, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve AI-calculated candidate matches for user reports."""
    size = limit or page_size or 20
    service = MatchService(db)
    items, total = await service.list_matches(
        user=current_user,
        report_id=report_id,
        min_confidence=min_confidence,
        page=page,
        page_size=size,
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


@router.post("/{match_id}/dismiss", response_model=MessageResponse)
async def dismiss_match(
    match_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Dismiss a candidate match recommendation."""
    service = MatchService(db)
    await service.dismiss_match(match_id, current_user)
    return {"message": "Match recommendation dismissed", "success": True}
