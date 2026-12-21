import uuid
from datetime import date, datetime

from sqlalchemy import (
    ARRAY,
    DATE,
    DECIMAL,
    Boolean,
    DateTime,
    ForeignKey,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..database import Base


class FixedExpense(Base):
    """Something a user pays every month or every so often ("Gasto fijo"):
    rent, the electricity bill, a car loan in installments, a card bill. Each month it applies
    to gets a FixedExpensePayment (see services/payment_schedule.py)."""

    __tablename__ = "fixed_expenses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    # expense | card_payment (paying a card statement, not new spending)
    kind: Mapped[str] = mapped_column(String(20), nullable=False, default="expense")
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="UYU")
    # fixed (changes every so often) | variable (changes every month)
    amount_type: Mapped[str] = mapped_column(String(10), nullable=False, default="fixed")
    amount: Mapped[float | None] = mapped_column(DECIMAL(12, 2), nullable=True)
    # monthly | every_n_months | months | once
    schedule: Mapped[str] = mapped_column(String(20), nullable=False, default="monthly")
    interval_months: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    months: Mapped[list[int] | None] = mapped_column(ARRAY(SmallInteger), nullable=True)
    # first day of the first / last month it covers
    start_period: Mapped[date] = mapped_column(DATE, nullable=False)
    end_period: Mapped[date | None] = mapped_column(DATE, nullable=True)
    installments_total: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    # number of the installment paid in start_period (e.g. 16 of 60)
    installments_first: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    # day the user wants to pay it; in the month before the one it covers when pay_month_before
    pay_day: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    pay_month_before: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # due day of the bill, always in the month it covers
    due_day: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    auto_debit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    payment_method: Mapped[str | None] = mapped_column(String(80), nullable=True)
    # account / customer number or transfer reference, Fernet (services/secret_box.py)
    reference_encrypted: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    category: Mapped["Category"] = relationship("Category")


class FixedExpensePayment(Base):
    """One fixed expense in one month: when the user plans to pay it, when it's
    due, how much, and whether it was paid."""

    __tablename__ = "fixed_expense_payments"
    __table_args__ = (
        UniqueConstraint("fixed_expense_id", "period", name="uq_fixed_expense_payment_period"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    fixed_expense_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("fixed_expenses.id", ondelete="CASCADE"), nullable=False
    )
    # first day of the month the payment covers
    period: Mapped[date] = mapped_column(DATE, nullable=False)
    planned_date: Mapped[date] = mapped_column(DATE, nullable=False)
    due_date: Mapped[date | None] = mapped_column(DATE, nullable=True)
    expected_amount: Mapped[float | None] = mapped_column(DECIMAL(12, 2), nullable=True)
    amount: Mapped[float | None] = mapped_column(DECIMAL(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="UYU")
    # pending | paid | skipped
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="pending")
    paid_on: Mapped[date | None] = mapped_column(DATE, nullable=True)
    payment_method: Mapped[str | None] = mapped_column(String(80), nullable=True)
    receipt_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    installment_num: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    source: Mapped[str] = mapped_column(String(10), nullable=False, default="app")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    fixed_expense: Mapped[FixedExpense] = relationship(FixedExpense)
