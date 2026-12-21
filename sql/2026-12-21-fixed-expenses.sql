-- Fixed expenses ("Gastos fijos"): what a user pays every month or every so
-- often (rent, the electricity bill, card bills...), and one payment row per fixed expense and
-- month that it covers, with the date they plan to pay it, the due date and
-- whether it was paid. Replaces the "Pagos Manuales" Google Sheet.
-- Run once by hand on Postgres (Render) BEFORE deploying the backend that uses it.
-- Additive: the previous backend keeps working with it.

BEGIN;

CREATE TABLE IF NOT EXISTS fixed_expenses (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name VARCHAR(120) NOT NULL,
    category_id VARCHAR(36) REFERENCES categories(id) ON DELETE SET NULL,
    -- expense | card_payment (paying a card statement: not counted as spending)
    kind VARCHAR(20) NOT NULL DEFAULT 'expense',
    currency VARCHAR(3) NOT NULL DEFAULT 'UYU',
    -- fixed (changes every so often) | variable (changes every month)
    amount_type VARCHAR(10) NOT NULL DEFAULT 'fixed',
    amount NUMERIC(12, 2),
    -- monthly | every_n_months | months | once
    schedule VARCHAR(20) NOT NULL DEFAULT 'monthly',
    interval_months SMALLINT NOT NULL DEFAULT 1 CHECK (interval_months BETWEEN 1 AND 24),
    months SMALLINT[],
    start_period DATE NOT NULL,
    end_period DATE,
    installments_total SMALLINT CHECK (installments_total > 0),
    installments_first SMALLINT CHECK (installments_first > 0),
    pay_day SMALLINT NOT NULL CHECK (pay_day BETWEEN 1 AND 31),
    pay_month_before BOOLEAN NOT NULL DEFAULT FALSE,
    due_day SMALLINT CHECK (due_day BETWEEN 1 AND 31),
    auto_debit BOOLEAN NOT NULL DEFAULT FALSE,
    payment_method VARCHAR(80),
    reference_encrypted TEXT,
    notes TEXT,
    active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_fixed_expenses_user_id ON fixed_expenses (user_id, active);

CREATE TABLE IF NOT EXISTS fixed_expense_payments (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    fixed_expense_id VARCHAR(36) NOT NULL REFERENCES fixed_expenses(id) ON DELETE CASCADE,
    -- first day of the month the payment covers
    period DATE NOT NULL,
    planned_date DATE NOT NULL,
    due_date DATE,
    expected_amount NUMERIC(12, 2),
    amount NUMERIC(12, 2),
    currency VARCHAR(3) NOT NULL DEFAULT 'UYU',
    -- pending | paid | skipped
    status VARCHAR(10) NOT NULL DEFAULT 'pending',
    paid_on DATE,
    payment_method VARCHAR(80),
    receipt_ref VARCHAR(120),
    installment_num SMALLINT,
    -- app | import
    source VARCHAR(10) NOT NULL DEFAULT 'app',
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_fixed_expense_payment_period UNIQUE (fixed_expense_id, period)
);
CREATE INDEX IF NOT EXISTS ix_fixed_expense_payments_user_period ON fixed_expense_payments (user_id, period);
CREATE INDEX IF NOT EXISTS ix_fixed_expense_payments_user_status ON fixed_expense_payments (user_id, status, planned_date);

COMMIT;
