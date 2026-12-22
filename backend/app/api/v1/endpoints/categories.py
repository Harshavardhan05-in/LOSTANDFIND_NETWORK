"""
FindNest Categories Endpoints.
"""

from __future__ import annotations

import uuid
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.category import Category
from app.schemas.claim import VerificationQuestionTemplateResponse
from app.services.verification_question_service import VerificationQuestionService

router = APIRouter()


class CategoryItem(BaseModel):
    id: uuid.UUID
    name: str
    icon: str | None = None
    slug: str
    description: str | None = None
    display_order: int = 0


@router.get("", response_model=list[CategoryItem])
@router.get("/", response_model=list[CategoryItem])
async def list_categories(db: AsyncSession = Depends(get_db)):
    """Retrieve all active lost & found item categories from PostgreSQL."""
    res = await db.execute(
        select(Category)
        .where(Category.is_active == True)
        .order_by(Category.display_order.asc(), Category.name.asc())
    )
    categories = res.scalars().all()
    return categories


@router.get(
    "/question-templates",
    response_model=list[VerificationQuestionTemplateResponse],
)
async def list_category_question_templates(
    category_id: uuid.UUID | None = Query(None),
    subcategory_id: uuid.UUID | None = Query(None),
    category_slug: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve reusable verification question templates for a category/subcategory."""
    service = VerificationQuestionService(db)
    return await service.get_templates_for_category(
        category_id=category_id,
        subcategory_id=subcategory_id,
        category_slug=category_slug,
    )
