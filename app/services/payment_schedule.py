"""Which months a fixed expense applies to, and the payment rows of a month.

A fixed expense ("gasto fijo") describes a recurring payment; each month it
applies to gets one FixedExpensePayment, created on demand when that month is
asked for (no cron). Only the current month and the next two are generated, so
browsing old months never makes up payments that weren't tracked then.

`period` is always the first day of the month a payment covers (the January
rent, even when it's paid on 30 December).
"""

import calendar
import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from ..models.fixed_expense import FixedExpense, FixedExpensePayment

URUGUAY_TZ = timezone(timedelta(hours=-3))
# How many months ahead of the current one get their payments generated
MONTHS_AHEAD = 2


def today_uy() -> date:
    return datetime.now(URUGUAY_TZ).date()


def current_period() -> date:
    return today_uy().replace(day=1)


def month_index(d: date) -> int:
    return d.year * 12 + d.month - 1


def add_months(period: date, n: int) -> date:
    idx = month_index(period) + n
    return date(idx // 12, idx % 12 + 1, 1)


def _day_in_month(year: int, month: int, day: int) -> date:
    return date(year, month, min(day, calendar.monthrange(year, month)[1]))


def _occurrence(fe: FixedExpense, period: date) -> int | None:
    """0-based number of the occurrence of `fe` in `period`, or None when the
    schedule doesn't include that month (ignoring installments and end)."""
    start = fe.start_period
    if period < start:
        return None
    diff = month_index(period) - month_index(start)
    if fe.schedule == "once":
        return 0 if diff == 0 else None
    if fe.schedule == "every_n_months":
        interval = max(fe.interval_months or 1, 1)
        return diff // interval if diff % interval == 0 else None
    if fe.schedule == "months":
        months = set(fe.months or [])
        if period.month not in months:
            return None
        count = 0
        p = start
        while p < period:
            if p.month in months:
                count += 1
            p = add_months(p, 1)
        return count
    return diff  # monthly


def installment_num(fe: FixedExpense, period: date) -> int | None:
    if not fe.installments_total:
        return None
    occurrence = _occurrence(fe, period)
    if occurrence is None:
        return None
    return (fe.installments_first or 1) + occurrence


def applies(fe: FixedExpense, period: date) -> bool:
    if fe.end_period and period > fe.end_period:
        return False
    if _occurrence(fe, period) is None:
        return False
    if fe.installments_total:
        return installment_num(fe, period) <= fe.installments_total
    return True


def next_period(fe: FixedExpense, after: date, limit: int = 24) -> date | None:
    """First month after `after` the fixed expense applies to (within `limit` months)."""
    p = add_months(after, 1)
    for _ in range(limit):
        if applies(fe, p):
            return p
        p = add_months(p, 1)
    return None


def planned_date(fe: FixedExpense, period: date) -> date:
    month = add_months(period, -1) if fe.pay_month_before else period
    return _day_in_month(month.year, month.month, fe.pay_day)


def due_date(fe: FixedExpense, period: date) -> date | None:
    if not fe.due_day:
        return None
    return _day_in_month(period.year, period.month, fe.due_day)


def last_paid_amount(db: Session, fe: FixedExpense, before: date | None = None):
    q = select(FixedExpensePayment.amount).where(
        FixedExpensePayment.fixed_expense_id == fe.id,
        FixedExpensePayment.status == "paid",
        FixedExpensePayment.amount.is_not(None),
    )
    if before is not None:
        q = q.where(FixedExpensePayment.period < before)
    return db.execute(q.order_by(FixedExpensePayment.period.desc()).limit(1)).scalar()


def expected_amount(db: Session, fe: FixedExpense, period: date):
    """Fixed: its amount. Variable: the last amount paid, else its estimate."""
    if fe.amount_type == "variable":
        last = last_paid_amount(db, fe, before=period)
        if last is not None:
            return last
    return fe.amount


def _payment_values(db: Session, fe: FixedExpense, period: date) -> dict:
    return {
        "planned_date": planned_date(fe, period),
        "due_date": due_date(fe, period),
        "expected_amount": expected_amount(db, fe, period),
        "currency": fe.currency,
        "payment_method": fe.payment_method,
        "installment_num": installment_num(fe, period),
    }


def generable(period: date) -> bool:
    current = current_period()
    return current <= period <= add_months(current, MONTHS_AHEAD)


def ensure_month(db: Session, user_id: str, period: date) -> None:
    """Create the missing pending payments of `period` for the user's active
    fixed expenses. Does nothing for months outside the generated window.
    Safe to repeat (ON CONFLICT DO NOTHING on fixed expense + period)."""
    if not generable(period):
        return
    fixed_expenses = db.execute(
        select(FixedExpense).where(FixedExpense.user_id == user_id, FixedExpense.active.is_(True))
    ).scalars().all()
    rows = [
        {
            "id": str(uuid.uuid4()),
            "user_id": user_id,
            "fixed_expense_id": fe.id,
            "period": period,
            "status": "pending",
            "source": "app",
            **_payment_values(db, fe, period),
        }
        for fe in fixed_expenses
        if applies(fe, period)
    ]
    if rows:
        db.execute(
            pg_insert(FixedExpensePayment)
            .values(rows)
            .on_conflict_do_nothing(constraint="uq_fixed_expense_payment_period")
        )
        db.commit()


def refresh_pending(db: Session, fe: FixedExpense) -> None:
    """After a fixed expense is edited (or paused): bring its pending payments
    from the current month on in line with it, and drop the ones of months it
    no longer applies to. Paid and skipped payments are never touched."""
    pending = db.execute(
        select(FixedExpensePayment).where(
            FixedExpensePayment.fixed_expense_id == fe.id,
            FixedExpensePayment.status == "pending",
            FixedExpensePayment.period >= current_period(),
        )
    ).scalars().all()
    for payment in pending:
        if not fe.active or not applies(fe, payment.period):
            db.delete(payment)
            continue
        for key, value in _payment_values(db, fe, payment.period).items():
            setattr(payment, key, value)
    db.commit()

