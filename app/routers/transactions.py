from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..dependencies import get_current_user
from ..models.category import Category
from ..models.statement import Statement
from ..models.transaction import Transaction
from ..models.user import User


router = APIRouter(prefix="/api/v1/transactions", tags=["transactions"])

DbDep = Annotated[Session, Depends(get_db)]
CurrentUserDep = Annotated[User, Depends(get_current_user)]


class TransactionItem(BaseModel):
    id: str
    date: str
    description: Optional[str]
    merchant: Optional[str]
    amount: float
    currency: str
    category_id: Optional[str]
    category_name: Optional[str]
    bank_name: Optional[str]

    class Config:
        from_attributes = True


class TransactionSummary(BaseModel):
    """Totals of every transaction matching the filters (not just the page)."""

    spent: float
    credits: float
    credits_count: int
    uncategorized: float
    uncategorized_count: int


class TransactionListResponse(BaseModel):
    items: list[TransactionItem]
    summary: TransactionSummary
    total: int
    page: int
    page_size: int
    total_pages: int


@router.get("/", response_model=TransactionListResponse)
def list_transactions(
    db: DbDep,
    current_user: CurrentUserDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    category_id: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    bank: Optional[str] = Query(default=None),
    currency: Optional[str] = Query(default=None),
    uncategorized: bool = Query(default=False),
):
    # Statement amounts: spend is positive, refunds and credits are negative
    base_query = (
        db.query(Transaction, Category.name.label("category_name"), Statement.bank_name)
        .outerjoin(Category, Transaction.category_id == Category.id)
        .outerjoin(Statement, Transaction.statement_id == Statement.id)
        .filter(Transaction.user_id == str(current_user.id))
    )

    if category_id:
        base_query = base_query.filter(Transaction.category_id == category_id)
    if start_date:
        base_query = base_query.filter(Transaction.date >= start_date)
    if end_date:
        base_query = base_query.filter(Transaction.date <= end_date)
    if search:
        pattern = f"%{search}%"
        base_query = base_query.filter(
            Transaction.description.ilike(pattern) | Transaction.merchant.ilike(pattern)
        )
    if bank:
        base_query = base_query.filter(Statement.bank_name == bank)
    if currency:
        base_query = base_query.filter(Transaction.currency == currency.upper())
    if uncategorized:
        base_query = base_query.filter(Transaction.category_id.is_(None))

    total = base_query.count()

    positive = case((Transaction.amount > 0, Transaction.amount), else_=0)
    negative = case((Transaction.amount < 0, -Transaction.amount), else_=0)
    no_category = Transaction.category_id.is_(None) & (Transaction.amount > 0)
    sums = base_query.with_entities(
        func.coalesce(func.sum(positive), 0),
        func.coalesce(func.sum(negative), 0),
        func.count(case((Transaction.amount < 0, 1))),
        func.coalesce(func.sum(case((no_category, Transaction.amount), else_=0)), 0),
        func.count(case((no_category, 1))),
    ).one()
    summary = TransactionSummary(
        spent=float(sums[0]),
        credits=float(sums[1]),
        credits_count=int(sums[2]),
        uncategorized=float(sums[3]),
        uncategorized_count=int(sums[4]),
    )

    transactions = (
        base_query.order_by(Transaction.date.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    items = []
    for tx, category_name, bank_name in transactions:
        items.append(
            TransactionItem(
                id=tx.id,
                date=str(tx.date),
                description=tx.description,
                merchant=tx.merchant,
                amount=float(tx.amount),
                currency=tx.currency,
                category_id=tx.category_id,
                category_name=category_name,
                bank_name=bank_name,
            )
        )

    total_pages = (total + page_size - 1) // page_size if total > 0 else 1

    return TransactionListResponse(
        items=items,
        summary=summary,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


class TransactionCategoryUpdate(BaseModel):
    # null removes the category
    category_id: Optional[str] = None


@router.patch("/{transaction_id}", response_model=TransactionItem)
def update_transaction_category(
    transaction_id: str, payload: TransactionCategoryUpdate, db: DbDep, current_user: CurrentUserDep
):
    """Change the category of a saved transaction (from the Transacciones page)."""
    transaction = (
        db.query(Transaction)
        .filter(Transaction.id == transaction_id, Transaction.user_id == str(current_user.id))
        .first()
    )
    if not transaction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transacción no encontrada")

    category = None
    if payload.category_id:
        category = (
            db.query(Category)
            .filter(Category.id == payload.category_id, Category.user_id == str(current_user.id))
            .first()
        )
        if not category:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Categoría no encontrada")

    transaction.category_id = category.id if category else None
    transaction.category_source = "user"
    db.commit()

    statement = db.query(Statement).filter(Statement.id == transaction.statement_id).first()
    return TransactionItem(
        id=transaction.id,
        date=str(transaction.date),
        description=transaction.description,
        merchant=transaction.merchant,
        amount=float(transaction.amount),
        currency=transaction.currency,
        category_id=transaction.category_id,
        category_name=category.name if category else None,
        bank_name=statement.bank_name if statement else None,
    )


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(transaction_id: str, db: DbDep, current_user: CurrentUserDep):
    transaction = (
        db.query(Transaction)
        .filter(Transaction.id == transaction_id, Transaction.user_id == str(current_user.id))
        .first()
    )
    if not transaction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transacción no encontrada")

    db.delete(transaction)
    db.commit()
    return None
