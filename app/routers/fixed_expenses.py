"""Fixed expenses ("Gastos fijos") and the payments of each month ("Pagos").

/fixed-expenses: what the user pays every month or every so often.
/payments: one row per fixed expense and month it covers, generated on demand
by services/payment_schedule.py, which the user marks as paid.
"""

from collections import defaultdict
from datetime import date
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import exists, select
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..dependencies import get_current_user
from ..models.category import Category
from ..models.fixed_expense import FixedExpense, FixedExpensePayment
from ..models.user import User
from ..schemas.fixed_expense import (
    CurrencyTotals,
    FixedExpenseCreate,
    FixedExpenseRead,
    FixedExpenseUpdate,
    MethodTotal,
    MonthPaymentsResponse,
    MonthSummary,
    NotDueItem,
    PaymentRead,
    PaymentUpdate,
    PayRequest,
    format_period,
    parse_period,
)
from ..services import payment_schedule as schedule
from ..services.secret_box import decrypt, encrypt

DbDep = Annotated[Session, Depends(get_db)]
CurrentUserDep = Annotated[User, Depends(get_current_user)]

fixed_router = APIRouter(prefix="/api/v1/fixed-expenses", tags=["fixed-expenses"])
payments_router = APIRouter(prefix="/api/v1/payments", tags=["payments"])


# ---------- helpers ----------

def _num(value) -> Optional[float]:
    return float(value) if value is not None else None


def _get_fixed(db: Session, user: User, fixed_id: str) -> FixedExpense:
    fe = db.execute(
        select(FixedExpense)
        .options(joinedload(FixedExpense.category))
        .where(FixedExpense.id == fixed_id, FixedExpense.user_id == str(user.id))
    ).scalar_one_or_none()
    if not fe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Gasto fijo no encontrado")
    return fe


def _get_payment(db: Session, user: User, payment_id: str) -> FixedExpensePayment:
    payment = db.execute(
        select(FixedExpensePayment)
        .options(joinedload(FixedExpensePayment.fixed_expense).joinedload(FixedExpense.category))
        .where(FixedExpensePayment.id == payment_id, FixedExpensePayment.user_id == str(user.id))
    ).scalar_one_or_none()
    if not payment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pago no encontrado")
    return payment


def _check_category(db: Session, user: User, category_id: Optional[str]) -> None:
    if not category_id:
        return
    found = db.execute(
        select(Category.id).where(Category.id == category_id, Category.user_id == str(user.id))
    ).scalar_one_or_none()
    if not found:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Categoría no encontrada")


def _apply(fe: FixedExpense, payload: FixedExpenseCreate) -> None:
    data = payload.model_dump(exclude={"reference"})
    data["start_period"] = parse_period(payload.start_period)
    data["end_period"] = parse_period(payload.end_period) if payload.end_period else None
    data["amount"] = payload.amount
    for key, value in data.items():
        setattr(fe, key, value)
    fe.reference_encrypted = encrypt(payload.reference) if payload.reference else None


def _fixed_read(db: Session, fe: FixedExpense) -> FixedExpenseRead:
    current = schedule.current_period()
    if not fe.active:
        next_p = None
    elif schedule.applies(fe, current):
        next_p = current
    else:
        next_p = schedule.next_period(fe, current)
    has_payments = db.execute(
        select(exists().where(FixedExpensePayment.fixed_expense_id == fe.id, FixedExpensePayment.status == "paid"))
    ).scalar()
    return FixedExpenseRead(
        id=fe.id,
        name=fe.name,
        category_id=fe.category_id,
        category_name=fe.category.name if fe.category else None,
        category_color=fe.category.color if fe.category else None,
        kind=fe.kind,
        currency=fe.currency,
        amount_type=fe.amount_type,
        amount=_num(fe.amount),
        last_paid_amount=_num(schedule.last_paid_amount(db, fe)),
        schedule=fe.schedule,
        interval_months=fe.interval_months,
        months=fe.months,
        start_period=format_period(fe.start_period),
        end_period=format_period(fe.end_period) if fe.end_period else None,
        installments_total=fe.installments_total,
        installments_first=fe.installments_first,
        pay_day=fe.pay_day,
        pay_month_before=fe.pay_month_before,
        due_day=fe.due_day,
        auto_debit=fe.auto_debit,
        payment_method=fe.payment_method,
        reference=decrypt(fe.reference_encrypted) if fe.reference_encrypted else None,
        notes=fe.notes,
        active=fe.active,
        next_period=format_period(next_p) if next_p else None,
        has_payments=bool(has_payments),
    )


def _payment_read(p: FixedExpensePayment) -> PaymentRead:
    fe = p.fixed_expense
    return PaymentRead(
        id=p.id,
        fixed_expense_id=fe.id,
        name=fe.name,
        category_id=fe.category_id,
        category_name=fe.category.name if fe.category else None,
        category_color=fe.category.color if fe.category else None,
        kind=fe.kind,
        amount_type=fe.amount_type,
        auto_debit=fe.auto_debit,
        period=format_period(p.period),
        planned_date=p.planned_date,
        due_date=p.due_date,
        expected_amount=_num(p.expected_amount),
        estimated=p.status == "pending" and fe.amount_type == "variable",
        amount=_num(p.amount),
        currency=p.currency,
        status=p.status,
        paid_on=p.paid_on,
        payment_method=p.payment_method,
        receipt_ref=p.receipt_ref,
        installment_num=p.installment_num,
        installments_total=fe.installments_total,
        notes=p.notes,
    )


def _sort_key(p: FixedExpensePayment):
    return (p.planned_date, p.due_date or date.max, p.fixed_expense.name.lower())


# ---------- fixed expenses ----------

@fixed_router.get("", response_model=list[FixedExpenseRead])
@fixed_router.get("/", response_model=list[FixedExpenseRead], include_in_schema=False)
def list_fixed_expenses(db: DbDep, current_user: CurrentUserDep):
    items = db.execute(
        select(FixedExpense)
        .options(joinedload(FixedExpense.category))
        .where(FixedExpense.user_id == str(current_user.id))
        .order_by(FixedExpense.active.desc(), FixedExpense.name)
    ).scalars().all()
    return [_fixed_read(db, fe) for fe in items]


@fixed_router.post("", response_model=FixedExpenseRead, status_code=status.HTTP_201_CREATED)
@fixed_router.post("/", response_model=FixedExpenseRead, status_code=status.HTTP_201_CREATED, include_in_schema=False)
def create_fixed_expense(payload: FixedExpenseCreate, db: DbDep, current_user: CurrentUserDep):
    _check_category(db, current_user, payload.category_id)
    fe = FixedExpense(user_id=str(current_user.id))
    _apply(fe, payload)
    db.add(fe)
    db.commit()
    schedule.ensure_month(db, str(current_user.id), schedule.current_period())
    schedule.ensure_month(db, str(current_user.id), schedule.add_months(schedule.current_period(), 1))
    return _fixed_read(db, _get_fixed(db, current_user, fe.id))


@fixed_router.put("/{fixed_id}", response_model=FixedExpenseRead)
def update_fixed_expense(fixed_id: str, payload: FixedExpenseUpdate, db: DbDep, current_user: CurrentUserDep):
    fe = _get_fixed(db, current_user, fixed_id)
    _check_category(db, current_user, payload.category_id)
    _apply(fe, payload)
    db.commit()
    schedule.refresh_pending(db, fe)
    if fe.active:
        schedule.ensure_month(db, str(current_user.id), schedule.current_period())
        schedule.ensure_month(db, str(current_user.id), schedule.add_months(schedule.current_period(), 1))
    return _fixed_read(db, _get_fixed(db, current_user, fe.id))


@fixed_router.delete("/{fixed_id}")
def delete_fixed_expense(fixed_id: str, db: DbDep, current_user: CurrentUserDep):
    """Deletes it, or pauses it (active=false) when it has paid payments, so
    their history stays. Returns {deleted} or {paused}."""
    fe = _get_fixed(db, current_user, fixed_id)
    has_paid = db.execute(
        select(exists().where(FixedExpensePayment.fixed_expense_id == fe.id, FixedExpensePayment.status == "paid"))
    ).scalar()
    if has_paid:
        fe.active = False
        db.commit()
        schedule.refresh_pending(db, fe)
        return {"paused": True, "deleted": False}
    db.delete(fe)
    db.commit()
    return {"paused": False, "deleted": True}


# ---------- payments ----------

@payments_router.get("", response_model=MonthPaymentsResponse)
@payments_router.get("/", response_model=MonthPaymentsResponse, include_in_schema=False)
def month_payments(
    db: DbDep,
    current_user: CurrentUserDep,
    period: Optional[str] = Query(default=None, description="AAAA-MM. Default: the current month, or the next one when the current has nothing left to pay"),
):
    user_id = str(current_user.id)
    current = schedule.current_period()
    if period:
        try:
            month = parse_period(period)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
        schedule.ensure_month(db, user_id, month)
    else:
        # Rent of next month is often paid at the end of this one: once the
        # current month has nothing pending, show the next.
        nxt = schedule.add_months(current, 1)
        schedule.ensure_month(db, user_id, current)
        schedule.ensure_month(db, user_id, nxt)
        pending_now = db.execute(
            select(exists().where(
                FixedExpensePayment.user_id == user_id,
                FixedExpensePayment.period == current,
                FixedExpensePayment.status == "pending",
            ))
        ).scalar()
        any_next = db.execute(
            select(exists().where(FixedExpensePayment.user_id == user_id, FixedExpensePayment.period == nxt))
        ).scalar()
        month = current if pending_now or not any_next else nxt

    payments = db.execute(
        select(FixedExpensePayment)
        .options(joinedload(FixedExpensePayment.fixed_expense).joinedload(FixedExpense.category))
        .where(FixedExpensePayment.user_id == user_id, FixedExpensePayment.period == month)
    ).scalars().all()
    payments = sorted(payments, key=_sort_key)

    totals: dict[str, dict[str, float]] = defaultdict(lambda: {"expected": 0.0, "paid": 0.0, "pending": 0.0})
    by_method: dict[tuple[str, str], float] = defaultdict(float)
    for p in payments:
        t = totals[p.currency]
        if p.status == "paid":
            value = float(p.amount or 0)
            t["paid"] += value
            t["expected"] += value
        elif p.status == "pending":
            value = float(p.expected_amount or 0)
            t["pending"] += value
            t["expected"] += value
            by_method[(p.payment_method or "Sin especificar", p.currency)] += value

    pending = [p for p in payments if p.status == "pending"]
    today = schedule.today_uy()
    upcoming_planned = [p.planned_date for p in pending if p.planned_date >= today]
    upcoming_due = [p.due_date for p in pending if p.due_date and p.due_date >= today]

    in_month = {p.fixed_expense_id for p in payments}
    others = db.execute(
        select(FixedExpense)
        .where(FixedExpense.user_id == user_id, FixedExpense.active.is_(True))
        .order_by(FixedExpense.name)
    ).scalars().all()
    not_due = []
    for fe in others:
        if fe.id in in_month or schedule.applies(fe, month):
            continue
        nxt_p = schedule.next_period(fe, max(month, schedule.add_months(current, -1)))
        not_due.append(NotDueItem(id=fe.id, name=fe.name, next_period=format_period(nxt_p) if nxt_p else None))

    return MonthPaymentsResponse(
        period=format_period(month),
        current_period=format_period(current),
        generated=schedule.generable(month),
        payments=[_payment_read(p) for p in payments],
        summary=MonthSummary(
            count=len([p for p in payments if p.status != "skipped"]),
            paid_count=len([p for p in payments if p.status == "paid"]),
            pending_count=len(pending),
            totals=[
                CurrencyTotals(currency=c, expected_total=round(v["expected"], 2), paid_total=round(v["paid"], 2), pending_total=round(v["pending"], 2))
                for c, v in sorted(totals.items(), key=lambda kv: kv[0] != "UYU")
            ],
            by_method=[
                MethodTotal(payment_method=m, currency=c, pending_total=round(v, 2))
                for (m, c), v in sorted(by_method.items(), key=lambda kv: -kv[1])
            ],
            next_planned_date=min(upcoming_planned) if upcoming_planned else None,
            next_due_date=min(upcoming_due) if upcoming_due else None,
        ),
        not_due=not_due,
    )


@payments_router.post("/{payment_id}/pay", response_model=PaymentRead)
def pay(payment_id: str, payload: PayRequest, db: DbDep, current_user: CurrentUserDep):
    payment = _get_payment(db, current_user, payment_id)
    fe = payment.fixed_expense
    payment.status = "paid"
    payment.amount = payload.amount
    payment.paid_on = payload.paid_on or schedule.today_uy()
    if payload.payment_method is not None:
        payment.payment_method = payload.payment_method.strip() or None
    if payload.receipt_ref is not None:
        payment.receipt_ref = payload.receipt_ref.strip() or None
    if payload.update_fixed_amount and fe.amount_type == "fixed":
        fe.amount = payload.amount
        later = db.execute(
            select(FixedExpensePayment).where(
                FixedExpensePayment.fixed_expense_id == fe.id,
                FixedExpensePayment.status == "pending",
                FixedExpensePayment.period > payment.period,
            )
        ).scalars().all()
        for p in later:
            p.expected_amount = payload.amount
    if fe.amount_type == "variable":
        # Later pending months expect the latest amount paid
        later = db.execute(
            select(FixedExpensePayment).where(
                FixedExpensePayment.fixed_expense_id == fe.id,
                FixedExpensePayment.status == "pending",
                FixedExpensePayment.period > payment.period,
            )
        ).scalars().all()
        for p in later:
            p.expected_amount = payload.amount
    db.commit()
    return _payment_read(_get_payment(db, current_user, payment_id))


@payments_router.post("/{payment_id}/unpay", response_model=PaymentRead)
def unpay(payment_id: str, db: DbDep, current_user: CurrentUserDep):
    payment = _get_payment(db, current_user, payment_id)
    payment.status = "pending"
    payment.amount = None
    payment.paid_on = None
    payment.receipt_ref = None
    db.commit()
    return _payment_read(_get_payment(db, current_user, payment_id))


@payments_router.patch("/{payment_id}", response_model=PaymentRead)
def update_payment(payment_id: str, payload: PaymentUpdate, db: DbDep, current_user: CurrentUserDep):
    """Change one month only: planned or due date, expected amount, notes, or
    skip it ("no corresponde este mes") / bring it back (status=pending)."""
    payment = _get_payment(db, current_user, payment_id)
    fields = payload.model_fields_set
    if "planned_date" in fields and payload.planned_date is not None:
        payment.planned_date = payload.planned_date
    if "due_date" in fields:
        payment.due_date = payload.due_date
    if "expected_amount" in fields:
        payment.expected_amount = payload.expected_amount
    if "notes" in fields:
        payment.notes = (payload.notes or "").strip() or None
    if "status" in fields and payload.status:
        if payment.status == "paid":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Primero desmarcá el pago")
        payment.status = payload.status
    db.commit()
    return _payment_read(_get_payment(db, current_user, payment_id))
