# AGENTS.md - Finview Backend

## Project Overview

FastAPI-based backend for Finview expense tracking app. Provides REST API for expense management and purchase tracking (shopping cart + shopping lists).

## Relationship with Frontend

- **Frontend URL**: `http://localhost:5173`
- **Frontend Repo**: Separate repo (`finview-frontend`)
- **API Base**: `/api/v1`
- **CORS**: Currently configured for `localhost:5173` and `localhost:3000`

## Commands

```bash
# Development
cp .env.development .env
uvicorn app.main:app --reload --port 8000

# Production
cp .env.production .env
# Edit .env with production values
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Environment Variables

Create a `.env` file (copy from `.env.development` or `.env.production`).

| Variable | Description | Required |
|----------|-------------|----------|
| `DATABASE_URL` | MySQL connection string | Yes |
| `SECRET_KEY` | JWT secret key. It also derives (HKDF) the key that encrypts the saved bank PDF passwords (`app/services/secret_box.py`), so rotating it logs everyone out and makes those passwords unreadable: users enter them again | Yes |
| `CORS_ORIGINS` | Comma-separated list of allowed origins | No |
| `ANTHROPIC_API_KEY` | Claude API key, used to parse statement PDFs (`app/services/statement_parser.py`) and categorize purchase products (`app/services/purchase_ai.py`). Without it both are off | No |
| `PURCHASE_AI_MODEL` | Claude model for purchase categorization (default `claude-opus-5-5`) | No |
| `PURCHASE_ASK_MODEL` | Claude model that answers questions about purchases (`app/services/purchase_ask.py`, default `claude-sonnet-5-5`) | No |
| `PURCHASE_ASK_DAILY_LIMIT` | Questions about purchases each user can ask per day, Uruguay time (default 10) | No |
| `STATEMENT_PARSER_MODEL` | Claude model that parses statement PDFs (default `claude-sonnet-5`, same as the Apps Script) | No |
| `MAX_FILE_SIZE_MB` | Max file size in MB | No |
| `EXTERNAL_IMPORT_SECRET` | Shared secret required (as `X-External-Import-Key` header) to call `POST /api/v1/statements/external` | No |
| `EXTERNAL_IMPORT_ALLOWED_EMAIL` | Only this account can use `POST /api/v1/statements/external` | No |
| `EMAIL_IMPORT_ADDRESS` | Gmail inbox users forward their bank emails to (`app/services/email_import.py`). Each user gets `local+TOKEN@domain`. Without it (or the app password) import by email is off | No |
| `EMAIL_IMPORT_APP_PASSWORD` | Gmail app password for that inbox (needs 2-step verification), used over IMAP and to send the notice emails over SMTP | No |
| `EMAIL_IMPORT_IMAP_HOST` | IMAP server (default `imap.gmail.com`) | No |
| `RESEND_API_KEY` | Resend API key. When set, notice emails (`app/services/email_notice.py`) are sent through Resend over HTTPS; otherwise through the import inbox's Gmail SMTP, which Render's free plan blocks (outbound ports 25, 465, 587). Without a verified domain Resend only delivers to the email of the Resend account | No |
| `RESEND_FROM` | Sender of those emails (default `Finview <onboarding@resend.dev>`; with a verified domain, an address on it) | No |
| `GOOGLE_CLIENT_ID` | OAuth client ID (type "Web application") from Google Cloud Console, with the frontend URLs as authorized JavaScript origins. The frontend needs the same value as `VITE_GOOGLE_CLIENT_ID`. Without it `POST /auth/google` answers 503 | No |
| `EMAIL_IMPORT_CRON_SECRET` | Secret the cron sends as `X-Cron-Secret` to `POST /api/v1/email-import/run` | No |

### Environment Files

- `.env.default` - Template with all variables (committed to repo)
- `.env.development` - Local development values (gitignored)
- `.env.production` - Production template with empty values (committed to repo)

**Setup for development:**
```bash
cp .env.development .env
```

## Project Structure

```
app/
├── main.py           # FastAPI app entry point, CORS config, router registration
├── config.py         # Configuration (DB URL, etc.)
├── database.py       # SQLAlchemy engine and session
├── dependencies.py   # Auth dependencies (get_current_user)
├── models/          # SQLAlchemy models
│   ├── user.py
│   ├── purchase.py   # Purchase (cart, lists, categories)
│   └── ...
├── routers/          # API endpoints
│   ├── auth.py
│   ├── purchase.py   # Purchase module endpoints
│   └── ...
├── schemas/         # Pydantic schemas (request/response models)
│   └── purchase.py
└── services/        # Business logic
```

## Database

- **Engine**: MySQL (local)
- **ORM**: SQLAlchemy
- **Migrations**: Alembic (see `alembic/versions/`)

### Key Tables

| Table | Description |
|-------|-------------|
| `users` | User accounts (`email_notifications`: send the import notice email) |
| `purchase_carts` | Shopping carts (active/completed) |
| `purchase_cart_items` | Items in carts |
| `purchase_lists` | Shopping lists (planning) |
| `purchase_list_items` | Items in lists |
| `purchase_categories` | Categories for purchases |
| `purchase_stores` | User's list of supermarkets; `purchase_carts.store_id` points here and `store_name` keeps a copy of the name |
| `purchase_products` | Products the user buys ("Agua 6L"), with an optional category and size; every cart item points to one via `product_id` |
| `email_imports` | What the import inbox received for a user: one row per PDF attachment (`kind=statement`, with `statement_id`) or Gmail's forwarding confirmation (`kind=gmail_confirmation`, code and link in `details`). The email itself is deleted. `users.import_token` is the user's forwarding address token and `statements.source` is `upload`, `email` or null (older rows) |
| `bank_pdf_passwords` | Per user and bank (unique on `user_id` + lowercase `bank_key`), the password of that bank's protected statement PDFs, Fernet-encrypted in `password_encrypted`. The email import tries them on protected PDFs, banks named in the sender, subject or filename first |
| `purchase_product_aliases` | Normalized names (`app/services/purchase_products.normalize_name`) that map to a product, so "Limones" finds "Limon" |
| `fixed_expenses` | "Gastos fijos": what the user pays every month or every so often (rent, the electricity bill, card bills). `kind` (`expense` / `card_payment`), `amount_type` (`fixed`: changes every so often / `variable`: every month), `schedule` (`monthly`, `every_n_months` + `interval_months`, `months` + `months[]`, `once`) from `start_period` to `end_period`, optional installments (`installments_total`, `installments_first`), `pay_day` (+ `pay_month_before`: the January rent is paid in December) and optional `due_day` (always in the month it covers), `payment_method`, `reference_encrypted` (Fernet, like the PDF passwords), `active` (paused ones keep their history) |
| `fixed_expense_payments` | One fixed expense in one month (`period` = first day of the month it covers, unique per fixed expense): `planned_date`, `due_date`, `expected_amount`, `status` (`pending` / `paid` / `skipped`), `amount`, `paid_on`, `receipt_ref`, `installment_num`. Created on demand by `app/services/payment_schedule.py` for the current month and the next two only |
| `purchase_questions` | Questions asked with `POST /purchase/ask`: the question, Claude's answer and optional table (`answer_table`), and the tokens used. History and daily limit |

There is no `create_all` at startup. Schema changes are SQL scripts in `sql/`, run by hand on Postgres (Render) before deploying the code that needs them.

## Core API Endpoints

All routes are under `/api/v1`. This covers everything outside the Purchase
module (see below for that).

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/register` | Create a user |
| POST | `/auth/login` | OAuth2 password flow (form-encoded `username`/`password`, `username` holds the email); returns `{access_token, token_type}` |
| POST | `/auth/google` | Sign in or sign up with Google: `{credential}` (the ID token from Google Identity Services); links an existing user with the same email or creates one without a password; returns `{access_token, token_type, is_new_user}` |
| GET | `/auth/me` | Current user (`first_name`, `last_name`, `has_password`, `google_linked`) |
| PUT | `/auth/me` | Edit the current user: `username`, `first_name`, `last_name` (only the fields sent; up to 100 characters, `""` or `null` clears a name). Google sign-in fills a name only while it was never set (`NULL`), so a cleared one stays `""` |
| POST | `/statements/` | Upload a PDF statement (multipart); creates a `Statement`, parses it in the background, status starts as `processing` |
| GET | `/statements/` | List the user's statements |
| GET | `/statements/{id}/status` | Poll parse status (`processing` → `pending_review` or `error`) |
| GET | `/statements/{id}` | Get parsed transactions for review (requires `pending_review`) |
| POST | `/statements/{id}/confirm` | Save reviewed/edited transactions as confirmed |
| DELETE | `/statements/{id}` | Delete a statement |
| GET | `/email-import` | Import by email: `enabled`, the user's forwarding `address` (created on first call), Gmail's latest forwarding confirmation (`code`, `link`, last 7 days) and the last 20 imported attachments with their statement status |
| PUT | `/email-import/notifications` | Body `{enabled}`: turns the notice email on or off for the user (`users.email_notifications`, on by default; also returned as `notifications` by `GET /email-import`). When the import inbox handles a PDF the user gets an email (`app/services/email_notice.py`): bank, period, totals per currency and a link to review it, or the reason it failed (e.g. protected PDF). Sent through Resend (HTTPS) when `RESEND_API_KEY` is set, else through Gmail SMTP (`smtp.gmail.com:587`) from the import inbox with `EMAIL_IMPORT_ADDRESS` / `EMAIL_IMPORT_APP_PASSWORD` (blocked on Render's free plan), to the user's email (never their `+TOKEN` address); the link and the logo (`apple-touch-icon.png`) use the first non-localhost `CORS_ORIGINS` entry (without one the email has neither). Subjects start with `Finview - `. Best effort: a send error is only logged. Nothing is sent for duplicates or emails without a PDF |
| POST | `/email-import/token` | New forwarding address; the old one stops working |
| GET | `/email-import/pdf-passwords` | Banks with a saved PDF password (`id`, `bank_name`, `updated_at`; the password is never returned) |
| PUT | `/email-import/pdf-passwords` | Save `{bank_name, password}` (encrypted); replaces the one for that bank, ignoring case |
| DELETE | `/email-import/pdf-passwords/{id}` | Remove a saved password |
| POST | `/email-import/run` | Reads the import inbox (header `X-Cron-Secret` = `EMAIL_IMPORT_CRON_SECRET`; called hourly by cron-job.org). Returns 202 and works in the background: each PDF is parsed like an upload and waits in `pending_review`; password-protected PDFs are opened with the user's saved bank passwords (below) and rejected if none works; only emails sent to a `+TOKEN` address from the last 14 days are read, and only those are moved to the trash: any other email stays untouched and unread, so the inbox can be an existing personal account |
| POST | `/statements/external` | Trusted external import — accepts an already-parsed statement as JSON (`category_name` per transaction, not `category_id`) and saves it directly as `confirmed`, skipping upload and review. Requires `X-External-Import-Key` header matching `EXTERNAL_IMPORT_SECRET`, and only works for the account in `EXTERNAL_IMPORT_ALLOWED_EMAIL`. Built for the Apps Script automation, not the web app. Optional `summary` (bank's official totals: `statement_total_uyu/usd`, insurance, interest, fees...) is stored in `statements.raw_json.summary` and used by `/stats/statement-report`. |
| GET | `/transactions/` | List transactions (filters + pagination) |
| DELETE | `/transactions/{id}` | Delete a transaction |
| GET | `/categories/` | List the user's categories |
| POST | `/categories/` | Create a category |
| PUT | `/categories/{id}` | Update a category |
| DELETE | `/categories/{id}` | Delete a category |
| POST | `/categories/seed` | Bulk-create a default set of categories |
| — | `?currency=UYU\|USD` | Accepted by summary, by-month, by-category, by-bank, top-merchants and trends. Without it UYU and USD amounts are summed together |
| GET | `/stats/summary` | Totals: transaction count, current/previous month spend, categories/statements count |
| GET | `/stats/by-month?months=N` | Spend grouped by calendar month |
| GET | `/stats/by-category?period=all\|latest` | Spend grouped by category. `latest` scopes to the date range of the most recently confirmed statement (by `period_end`) instead of all-time |
| GET | `/stats/category-trends?months=N&bank=` | Spend per category month by month (calendar month of the transaction date), last N months (default 6, max 24) ending at the latest transaction, zeros for empty months. Returns `{months, categories: [{category, totals, total}], totals}`; `bank` narrows to one bank (names from `/by-bank`). Accepts `currency` |
| GET | `/stats/by-bank?period=all\|latest` | Spend grouped by bank; same `period` semantics |
| GET | `/stats/top-merchants?limit=N&period=all\|latest` | Top merchants by spend; same `period` semantics |
| GET | `/stats/statement-report?statement_id=` | One confirmed statement (default: latest by `period_end`) broken down by currency and category, like the monthly report email. Amounts keep their sign. `statement_total` and `other_charges` (official total minus categorized) come from `raw_json.summary` and are `null` when the statement has none |
| GET | `/fixed-expenses` | The user's fixed expenses, with the category, the decrypted `reference`, `last_paid_amount`, `next_period` (next month it applies to) and `has_payments` |
| POST | `/fixed-expenses` | Create one (periods as `AAAA-MM`); generates its pending payments of this month and the next |
| PUT | `/fixed-expenses/{id}` | Replace it; its pending payments from this month on are recalculated (dates, expected amount) or dropped if the month no longer applies. Paid ones never change |
| DELETE | `/fixed-expenses/{id}` | Deletes it, or pauses it (`active=false`) when it has paid payments. Returns `{deleted, paused}` |
| GET | `/payments?period=AAAA-MM` | Payments of a month, sorted by planned date, with `summary` (counts, totals per currency, pending by payment method, next planned and due dates) and `not_due` (active fixed expenses that don't apply that month, with their next month). Generates the missing ones for the current month and the next two (`generated`); older months show only what was saved. Without `period`: the current month, or the next one once the current has nothing pending |
| POST | `/payments/{id}/pay` | `{amount, paid_on?, payment_method?, receipt_ref?, update_fixed_amount?}`: mark as paid (`paid_on` defaults to today in Uruguay). `update_fixed_amount` makes a fixed amount the new one for the fixed expense and its later pending months; a variable one's later pending months always expect the last amount paid |
| POST | `/payments/{id}/unpay` | Back to pending |
| PATCH | `/payments/{id}` | Only that month: `planned_date`, `due_date`, `expected_amount`, `notes`, `status` (`skipped` / `pending`; 409 if paid) |
| GET | `/stats/trends?days=N` | Daily totals for the last N days (from today's date, not from the latest transaction — days with no transactions simply don't appear, they aren't zero-filled) |

## Purchase Module (Módulo de Compras)

Independent from expense tracking. Uses `purchase_` prefix for all tables.

### Business Logic (shared with Frontend)

1. **Shopping Cart**: Only 1 active cart at a time per user
2. **Shopping Lists**: User can have N lists for pre-shopping planning
3. **Categories**: Independent from expense categories, manually created
4. **Stores**: Each cart belongs to a supermarket from the user's editable list
5. **Products**: Every cart item is linked to a product, found by its normalized name (lowercase, no accents, singular) or created. The product's category is copied to its items (`categorized_by = "product"`); a category picked for one item wins for that item (`"manual"`) and becomes the product's if it had none. Logic in `app/services/purchase_products.py`
6. **Flow**: Add items from list → checkbox prompts for price/quantity → adds to cart

### API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/purchase/categories` | List categories |
| POST | `/purchase/categories` | Create category |
| GET | `/purchase/products` | List products with times bought, total spent, min/last/max price and last store |
| PUT | `/purchase/products/{id}` | Rename, set or clear (`null`) the category (copied to its items), set the size |
| POST | `/purchase/products/{id}/merge` | Merge into `into_product_id`: items and aliases move there |
| POST | `/purchase/products/categorize` | Categorize with Claude every product without a category (new categories get `created_by_ai`); also stores "same as product X" suggestions and notes. Runs automatically in the background after completing a cart. 503 without `ANTHROPIC_API_KEY` |
| POST | `/purchase/products/{id}/dismiss-suggestion` | Clear Claude's suggestion and note on a product |
| GET | `/purchase/products/unlinked-items` | Count of items without a product (history from before products) |
| POST | `/purchase/products/link-items` | Link those items to products by name; safe to repeat |
| GET | `/purchase/analytics?months=12&carts=12` | Analysis of completed carts (Uruguay time, `months=0` = all): spend per category per month and per cart, category totals and colors, top products, price changes (last vs previous price), personal inflation index (geometric mean of price ratios of products bought in consecutive months) and cheapest store per product. Logic in `app/services/purchase_analytics.py` |
| GET | `/purchase/analytics/products/{id}/prices` | Every price paid for a product, with date and store |
| GET | `/purchase/ask` | Questions in plain language: `enabled`, `daily_limit`, `remaining_today` and the last 10 questions with their answers |
| POST | `/purchase/ask` | `{question}` (up to 500 characters): Claude answers about the user's completed carts with read-only tools over `purchase_analytics` data (catalog, spending grouped by period/category/store/product/cart, product prices, price changes, store comparison, basket index); no SQL from the model, always the logged-in user's data. Returns `{id, question, answer, table, created_at, remaining_today}` (`table` is `{columns, rows}` or null) and saves it in `purchase_questions`. 429 past the daily limit, 503 without `ANTHROPIC_API_KEY`, 502 if Claude fails. Logic in `app/services/purchase_ask.py` |
| GET | `/purchase/stores` | List the user's supermarkets, most used first |
| POST | `/purchase/stores` | Create a supermarket (names are unique per user, ignoring case) |
| PUT | `/purchase/stores/{id}` | Rename a supermarket; also renames `store_name` on its carts |
| DELETE | `/purchase/stores/{id}` | Delete a supermarket; its carts keep their `store_name` and get `store_id = NULL` |
| GET | `/purchase/carts` | List carts (with pagination) |
| GET | `/purchase/carts/active` | Get active cart |
| POST | `/purchase/carts` | Create cart with `store_id` (from the list) or `store_name` (matched against the list ignoring case, and added to it if new) |
| GET | `/purchase/carts/{id}` | Get cart details |
| POST | `/purchase/carts/{id}/items` | Add item to cart. Accepts an optional client-generated `id` (UUID): re-sending the same id returns the existing item instead of adding it twice, so the frontend can queue adds made without signal and retry them safely |
| POST | `/purchase/carts/{id}/complete` | Complete cart |
| GET | `/purchase/lists` | List shopping lists |
| POST | `/purchase/lists` | Create shopping list |
| GET | `/purchase/lists/{id}` | Get list details |
| POST | `/purchase/lists/{id}/items/{item_id}/add-to-cart/{cart_id}` | Add single item to cart |
| GET | `/purchase/stats` | Get purchase statistics |

## Naming Conventions

- **Models**: `PascalCase` (e.g., `PurchaseCart`)
- **Schemas**: `PascalCase` with `Schema` suffix (e.g., `PurchaseCartCreate`)
- **Routers**: `snake_case` (e.g., `purchase.py`)
- **Database tables**: `snake_case` with prefixes (e.g., `purchase_carts`)
- **UUIDs**: Use `UUID` type, store as strings

## Auth

- JWT-based authentication
- Dependencies: `get_current_user`, `CurrentUserDep`

## Adding New Endpoints

1. Create/update model in `app/models/`
2. Create/update schema in `app/schemas/`
3. Add router in `app/routers/` or extend existing
4. Register router in `app/main.py`

## Linting & Type Checking

```bash
# Run any linting tools if configured
```

## Notes

- All monetary values stored as floats
- Timestamps use UTC
- Purchase module is independent from transaction/expense module
