import re
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

PERIOD_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def parse_period(value: str) -> date:
    """'2027-01' -> date(2027, 1, 1)"""
    if not PERIOD_RE.match(value or ""):
        raise ValueError("El mes tiene que tener el formato AAAA-MM")
    year, month = value.split("-")
    return date(int(year), int(month), 1)


def format_period(value: date) -> str:
    return f"{value.year:04d}-{value.month:02d}"


class FixedExpenseBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    category_id: Optional[str] = None
    kind: Literal["expense", "card_payment"] = "expense"
    currency: Literal["UYU", "USD"] = "UYU"
    amount_type: Literal["fixed", "variable"] = "fixed"
    amount: Optional[float] = Field(default=None, ge=0)
    schedule: Literal["monthly", "every_n_months", "months", "once"] = "monthly"
    interval_months: int = Field(default=1, ge=1, le=24)
    months: Optional[list[int]] = None
    # "AAAA-MM"
    start_period: str
    end_period: Optional[str] = None
    installments_total: Optional[int] = Field(default=None, ge=1, le=999)
    installments_first: Optional[int] = Field(default=None, ge=1, le=999)
    pay_day: int = Field(ge=1, le=31)
    pay_month_before: bool = False
    due_day: Optional[int] = Field(default=None, ge=1, le=31)
    auto_debit: bool = False
    payment_method: Optional[str] = Field(default=None, max_length=80)
    # account / customer number or transfer reference; stored encrypted
    reference: Optional[str] = Field(default=None, max_length=200)
    notes: Optional[str] = Field(default=None, max_length=2000)
    active: bool = True

    @field_validator("name", "payment_method", "reference", "notes")
    @classmethod
    def _strip(cls, value):
        if value is None:
            return None
        value = value.strip()
        return value or None

    @field_validator("start_period", "end_period")
    @classmethod
    def _period(cls, value):
        if value is None:
            return None
        parse_period(value)
        return value

    @field_validator("months")
    @classmethod
    def _months(cls, value):
        if value is None:
            return None
        months = sorted(set(value))
        if not months or any(m < 1 or m > 12 for m in months):
            raise ValueError("Los meses van del 1 al 12")
        return months

    @model_validator(mode="after")
    def _consistent(self):
        if not self.name:
            raise ValueError("Falta el nombre")
        if self.schedule == "months" and not self.months:
            raise ValueError("Elegí al menos un mes")
        if self.schedule != "months":
            self.months = None
        if self.schedule != "every_n_months":
            self.interval_months = 1
        if self.schedule == "once":
            self.installments_total = None
            self.end_period = None
        if self.installments_total:
            self.installments_first = self.installments_first or 1
            if self.installments_first > self.installments_total:
                raise ValueError("La primera cuota no puede ser mayor que el total de cuotas")
        else:
            self.installments_first = None
        if self.end_period and parse_period(self.end_period) < parse_period(self.start_period):
            raise ValueError("El último mes no puede ser anterior al primero")
        if self.amount_type == "fixed" and self.amount is None:
            raise ValueError("Falta el importe")
        return self


class FixedExpenseCreate(FixedExpenseBase):
    pass


class FixedExpenseUpdate(FixedExpenseBase):
    pass


class FixedExpenseRead(BaseModel):
    id: str
    name: str
    category_id: Optional[str]
    category_name: Optional[str]
    category_color: Optional[str]
    kind: str
    currency: str
    amount_type: str
    amount: Optional[float]
    # variable: the last amount paid (what the next payment will expect)
    last_paid_amount: Optional[float]
    schedule: str
    interval_months: int
    months: Optional[list[int]]
    start_period: str
    end_period: Optional[str]
    installments_total: Optional[int]
    installments_first: Optional[int]
    pay_day: int
    pay_month_before: bool
    due_day: Optional[int]
    auto_debit: bool
    payment_method: Optional[str]
    reference: Optional[str]
    notes: Optional[str]
    active: bool
    # next month (from the current one on) it applies to, "AAAA-MM" or null
    next_period: Optional[str]
    has_payments: bool


class PaymentRead(BaseModel):
    id: str
    fixed_expense_id: str
    name: str
    category_id: Optional[str]
    category_name: Optional[str]
    category_color: Optional[str]
    kind: str
    amount_type: str
    auto_debit: bool
    period: str
    planned_date: date
    due_date: Optional[date]
    expected_amount: Optional[float]
    # True while pending and the expected amount is an estimate (variable)
    estimated: bool
    amount: Optional[float]
    currency: str
    status: str
    paid_on: Optional[date]
    payment_method: Optional[str]
    receipt_ref: Optional[str]
    installment_num: Optional[int]
    installments_total: Optional[int]
    notes: Optional[str]


class CurrencyTotals(BaseModel):
    currency: str
    expected_total: float
    paid_total: float
    pending_total: float


class MethodTotal(BaseModel):
    payment_method: str
    currency: str
    pending_total: float


class NotDueItem(BaseModel):
    id: str
    name: str
    next_period: Optional[str]


class MonthSummary(BaseModel):
    count: int
    paid_count: int
    pending_count: int
    totals: list[CurrencyTotals]
    by_method: list[MethodTotal]
    next_planned_date: Optional[date]
    next_due_date: Optional[date]


class MonthPaymentsResponse(BaseModel):
    period: str
    current_period: str
    # whether this month's payments are generated from the fixed expenses
    # (current month and the next two); older months show only what was saved
    generated: bool
    payments: list[PaymentRead]
    summary: MonthSummary
    not_due: list[NotDueItem]


class PayRequest(BaseModel):
    amount: float = Field(ge=0)
    paid_on: Optional[date] = None
    payment_method: Optional[str] = Field(default=None, max_length=80)
    receipt_ref: Optional[str] = Field(default=None, max_length=120)
    # fixed expenses: use this amount from now on (the fixed expense and its
    # later pending payments)
    update_fixed_amount: bool = False


class PaymentUpdate(BaseModel):
    planned_date: Optional[date] = None
    due_date: Optional[date] = None
    expected_amount: Optional[float] = Field(default=None, ge=0)
    notes: Optional[str] = Field(default=None, max_length=2000)
    status: Optional[Literal["pending", "skipped"]] = None
