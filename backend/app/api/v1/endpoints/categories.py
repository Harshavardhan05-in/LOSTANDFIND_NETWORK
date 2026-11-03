"""
FindNest Categories Endpoints.
"""

from __future__ import annotations

import uuid
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.category import Category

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
