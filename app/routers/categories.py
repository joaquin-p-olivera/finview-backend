from datetime import date
from typing import Annotated, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..database import get_db
from ..dependencies import get_current_user
from ..models.category import Category
from ..models.transaction import Transaction
from ..models.user import User
from ..schemas.category import CategoryCreate, CategoryRead, CategoryUpdate


router = APIRouter(prefix="/api/v1/categories", tags=["categories"])

DbDep = Annotated[Session, Depends(get_db)]
CurrentUserDep = Annotated[User, Depends(get_current_user)]


@router.get("/", response_model=List[CategoryRead])
def list_categories(db: DbDep, current_user: CurrentUserDep):
    user_id = str(current_user.id)
    categories = (
        db.query(Category)
        .filter(Category.user_id == current_user.id)
        .order_by(Category.created_at.asc())
        .all()
    )
    counts = dict(
        db.query(Transaction.category_id, func.count(Transaction.id))
        .filter(Transaction.user_id == user_id, Transaction.category_id.isnot(None))
        .group_by(Transaction.category_id)
        .all()
    )

    # Spend in pesos per category in the latest month with spend: statements
    # arrive after the month closes, so the calendar month is usually empty.
    spent: dict = {}
    usage_month = None
    spend_filters = (Transaction.user_id == user_id, Transaction.currency == "UYU", Transaction.amount > 0)
    latest = db.query(func.max(Transaction.date)).filter(*spend_filters).scalar()
    if latest:
        start = date(latest.year, latest.month, 1)
        end = date(latest.year + (latest.month == 12), latest.month % 12 + 1, 1)
        usage_month = f"{latest.year}-{latest.month:02d}"
        spent = dict(
            db.query(Transaction.category_id, func.sum(Transaction.amount))
            .filter(*spend_filters, Transaction.date >= start, Transaction.date < end)
            .group_by(Transaction.category_id)
            .all()
        )

    result = []
    for category in categories:
        read = CategoryRead.model_validate(category)
        read.transactions_count = counts.get(category.id, 0)
        read.month_spent = float(spent.get(category.id) or 0)
        read.usage_month = usage_month
        result.append(read)
    return result


@router.post("/", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
def create_category(
    category_in: CategoryCreate,
    db: DbDep,
    current_user: CurrentUserDep,
):
    exists = (
        db.query(Category)
        .filter(Category.user_id == current_user.id, Category.name == category_in.name)
        .first()
    )
    if exists:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya tenés una categoría con ese nombre",
        )
    category = Category(
        user_id=current_user.id,
        name=category_in.name,
        color=category_in.color,
        icon=category_in.icon,
    )
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


@router.put("/{category_id}", response_model=CategoryRead)
def update_category(
    category_id: UUID,
    category_update: CategoryUpdate,
    db: DbDep,
    current_user: CurrentUserDep,
):
    category = (
        db.query(Category)
        .filter(Category.id == category_id, Category.user_id == current_user.id)
        .first()
    )
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Categoría no encontrada")

    if category_update.name is not None:
        exists = (
            db.query(Category)
            .filter(
                Category.user_id == current_user.id,
                Category.name == category_update.name,
                Category.id != category_id,
            )
            .first()
        )
        if exists:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ya tenés otra categoría con ese nombre",
            )

    for field, value in category_update.model_dump(exclude_unset=True).items():
        setattr(category, field, value)

    db.add(category)
    db.commit()
    db.refresh(category)
    return category


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    category_id: UUID,
    db: DbDep,
    current_user: CurrentUserDep,
):
    category = (
        db.query(Category)
        .filter(Category.id == category_id, Category.user_id == current_user.id)
        .first()
    )
    if not category:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Categoría no encontrada")

    db.delete(category)
    db.commit()
    return None


@router.post("/seed", response_model=List[CategoryRead])
def seed_categories(
    categories_in: List[CategoryCreate],
    db: DbDep,
    current_user: CurrentUserDep,
):
    created: list[Category] = []
    for cat in categories_in:
        exists = (
            db.query(Category)
            .filter(Category.user_id == current_user.id, Category.name == cat.name)
            .first()
        )
        if exists:
            continue
        category = Category(
            user_id=current_user.id,
            name=cat.name,
            color=cat.color,
            icon=cat.icon,
        )
        db.add(category)
        created.append(category)

    if created:
        db.commit()
        for c in created:
            db.refresh(c)

    return created

