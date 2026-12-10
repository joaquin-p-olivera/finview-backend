from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class CategoryBase(BaseModel):
    name: str
    color: Optional[str] = None
    icon: Optional[str] = None


class CategoryCreate(CategoryBase):
    pass


class CategoryUpdate(BaseModel):
    name: Optional[str] = None
    color: Optional[str] = None
    icon: Optional[str] = None


class CategoryRead(CategoryBase):
    id: UUID
    created_at: datetime
    # Filled by GET /categories only: saved transactions in the category, and
    # what was spent in pesos in `usage_month` (the latest month with spend).
    transactions_count: int = 0
    month_spent: float = 0
    usage_month: Optional[str] = None

    model_config = {"from_attributes": True}

