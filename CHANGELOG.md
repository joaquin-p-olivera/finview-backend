# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/), and this project adheres
to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.12.0] - 23 Dec 2026

### Added

- Gastos fijos and the payments of each month ("Pagos"): `fixed_expenses` (fixed or variable amount, monthly / every N months / specific months / once, installments, day to pay it and optional due day, payment method, encrypted reference) and `fixed_expense_payments` (one per month it covers, with planned date, due date, expected amount and the paid check), generated on demand for the current month and the next two. New `/fixed-expenses` and `/payments` endpoints. Needs `sql/2026-12-21-fixed-expenses.sql` run before deploying. ([#105](https://github.com/joaquin-p-olivera/finview-backend/pull/105))

## [1.11.0] - 18 Dec 2026

### Added

- `GET /categories` returns, for each category, `transactions_count` and `month_spent` (pesos spent in `usage_month`, the latest month with spend), for the restyled Categorías page. No SQL needed. ([#102](https://github.com/joaquin-p-olivera/finview-backend/pull/102))

## [1.10.0] - 10 Dec 2026

### Added

- First and last name of each user (`first_name`, `last_name` in `GET /auth/me`, editable with `PUT /auth/me`, up to 100 characters). Google sign-in saves the name Google gives (on sign-up, when linking an existing account, and on the next sign-in of accounts already linked), without overwriting a name the user set or cleared. Needs `sql/2026-12-09-user-names.sql` run before deploying. ([#96](https://github.com/joaquin-p-olivera/finview-backend/pull/96))
- `GET /transactions` returns a `summary` with the totals of everything matching the filters (spent, refunds/credits, uncategorized) and accepts `bank`, `currency` and `uncategorized` filters; search also matches the merchant. New `PATCH /transactions/{id}` changes the category of a saved transaction. ([#98](https://github.com/joaquin-p-olivera/finview-backend/pull/98))
- Purchase pages get more detail: `GET /purchase/lists` returns `items_count`, `checked_count` and a `preview` of the first unchecked items; `GET /purchase/lists/{id}` gives each item the category of the product with that name; `GET /purchase/stores` returns `carts_count` and `last_cart_total`; `GET /purchase/categories` returns `products_count`; `GET /purchase/stats` returns `previous_total` (same length of time just before). No SQL needed. ([#99](https://github.com/joaquin-p-olivera/finview-backend/pull/99))

### Changed

- Error messages the API returns no longer name Claude or the AI provider: statement parsing, product categorization and "AI not configured" errors now use neutral wording ("Error interno con el modelo de IA…", "Problemas al leer el estado de cuenta con IA", "…no está disponible por ahora"). These texts also reach the import-failed email. The server logs still name Claude when a request to it fails. ([#97](https://github.com/joaquin-p-olivera/finview-backend/pull/97))

## [1.9.0] - 8 Dec 2026

### Changed

- Bump `anthropic` from 2.3.0 to 2.17.0. Same API version (`2026-10-21`), no code changes. ([#88](https://github.com/joaquin-p-olivera/finview-backend/pull/88))
- Bump `pypdf` from 6.21.4 to 7.2.0. Only used to decrypt protected PDFs; same results on plain, RC4 and AES PDFs. Needs Python 3.10+ and `cryptography` 43+ (already met). ([#89](https://github.com/joaquin-p-olivera/finview-backend/pull/89))
- Bump `fastapi` from 0.162.0 to 0.165.0. ([#85](https://github.com/joaquin-p-olivera/finview-backend/pull/85))
- Bump `uvicorn` from 0.54.0 to 0.55.0. ([#91](https://github.com/joaquin-p-olivera/finview-backend/pull/91))
- Bump `pydantic` from 2.14.2 to 2.14.4. ([#93](https://github.com/joaquin-p-olivera/finview-backend/pull/93))
- Bump `pydantic-settings` from 2.16.2 to 2.16.4. ([#86](https://github.com/joaquin-p-olivera/finview-backend/pull/86))
- Bump `google-auth` from 2.62.0 to 2.63.1. ([#84](https://github.com/joaquin-p-olivera/finview-backend/pull/84))
- Bump `email-validator` from 2.3.0 to 2.4.0. ([#90](https://github.com/joaquin-p-olivera/finview-backend/pull/90))
- Bump `python-multipart` from 0.0.32 to 0.0.34. ([#92](https://github.com/joaquin-p-olivera/finview-backend/pull/92))
- Bump `pymysql` from 1.2.3 to 1.2.4. ([#87](https://github.com/joaquin-p-olivera/finview-backend/pull/87))

## [1.8.0] - 3 Nov 2026

### Changed

- Bump `anthropic` from 1.11.0 to 2.3.0. The SDK now sends API version `2026-10-21` and the API key as `Authorization: Bearer`; the app sends none of what that version rejects (`temperature`, `top_p`, `top_k`, documents in assistant turns, citations in user turns), so no code changes. ([#77](https://github.com/joaquin-p-olivera/finview-backend/pull/77))
- Bump `fastapi` from 0.141.1 to 0.162.0. ([#76](https://github.com/joaquin-p-olivera/finview-backend/pull/76))
- Bump `pydantic` from 2.13.5 to 2.14.2. ([#78](https://github.com/joaquin-p-olivera/finview-backend/pull/78))
- Bump `pydantic-settings` from 2.15.0 to 2.16.2. ([#81](https://github.com/joaquin-p-olivera/finview-backend/pull/81))
- Bump `SQLAlchemy` from 2.1.1 to 2.1.6. ([#79](https://github.com/joaquin-p-olivera/finview-backend/pull/79))
- Bump `pypdf` from 6.19.0 to 6.21.4. ([#80](https://github.com/joaquin-p-olivera/finview-backend/pull/80))
- Bump `alembic` from 1.20.0 to 1.20.1. ([#75](https://github.com/joaquin-p-olivera/finview-backend/pull/75))

## [1.7.0] - 17 Oct 2026

### Added

- Questions about purchases in plain language: `POST /api/v1/purchase/ask` with `{question}` (for example "¿cuánto gasté en carne este año vs el pasado?") answers with a short text and an optional table. Claude gets read-only tools over the user's completed carts (catalog, spending grouped by period, category, store, product or cart, a product's prices, price changes, store comparison and personal inflation), never writes SQL and only sees the logged-in user's data. Each user can ask `PURCHASE_ASK_DAILY_LIMIT` questions a day (default 10); `GET /api/v1/purchase/ask` returns what's left today and the last 10 questions. Model configurable with `PURCHASE_ASK_MODEL` (default `claude-sonnet-5-5`); needs `ANTHROPIC_API_KEY` and `sql/2026-10-17-purchase-questions.sql` run on the database before deploying. ([#71](https://github.com/joaquin-p-olivera/finview-backend/pull/71))

- Sign in or sign up with Google: `POST /api/v1/auth/google` takes the ID token Google Identity Services gives the frontend (`{credential}`), checks it with `google-auth` against `GOOGLE_CLIENT_ID` (only verified emails) and returns the usual token plus `is_new_user`. An existing user with the same email is linked to the Google account and keeps its password and data; otherwise a new user is created without a password (username from the email), which can only sign in with Google. `GET /api/v1/auth/me` adds `has_password` and `google_linked`. Needs `GOOGLE_CLIENT_ID` and `sql/2026-10-13-google-login.sql` run on the database before deploying. ([#67](https://github.com/joaquin-p-olivera/finview-backend/pull/67))

## [1.6.0] - 11 Oct 2026

### Added

- `GET /api/v1/stats/category-trends`: spend per category month by month (last `months` months ending at the latest transaction, empty months as zeros), optionally for one `bank` and one `currency`, with the monthly totals. Feeds the new evolution page of the frontend. ([#63](https://github.com/joaquin-p-olivera/finview-backend/pull/63))

- Notice emails can be sent through Resend over HTTPS: set `RESEND_API_KEY` (and optionally `RESEND_FROM`, default `Finview <onboarding@resend.dev>`). Render's free plan blocks outbound SMTP ports, so the Gmail SMTP path added with the notice emails could not connect there (`Network is unreachable`); without the key it is still used. Without a verified domain Resend only delivers to the email of your Resend account. ([#61](https://github.com/joaquin-p-olivera/finview-backend/pull/61))

- Saved PDF passwords per bank for the email import, so protected statements (Santander uses the holder's ID number) can be imported without uploading them by hand: `GET/PUT /api/v1/email-import/pdf-passwords` and `DELETE /api/v1/email-import/pdf-passwords/{id}`. Passwords are stored encrypted with Fernet (key derived from `SECRET_KEY`; rotating it makes them unreadable) and never returned by the API. On a protected PDF the import tries the saved passwords, those of banks named in the sender, subject or filename first. Needs `sql/2026-10-10-bank-pdf-passwords.sql` run on the database before deploying. ([#58](https://github.com/joaquin-p-olivera/finview-backend/pull/58))
- Email notice when a statement arrives by email: after the import inbox handles a PDF, the user gets a Finview-styled email (logo header, subject `Finview - Llegó tu estado de cuenta`) with the bank, period, totals per currency and a link to review it, or the reason it failed (for example a password-protected PDF). It is sent through Gmail SMTP from the import inbox itself, reusing `EMAIL_IMPORT_ADDRESS` and `EMAIL_IMPORT_APP_PASSWORD` (no new variables; the link uses the first non-localhost `CORS_ORIGINS` entry), to the user's own email. Each user can turn it off with `PUT /api/v1/email-import/notifications` (`users.email_notifications`, on by default; `GET /api/v1/email-import` returns it as `notifications`). Needs `sql/2026-10-10-email-notifications.sql` run on the database before deploying. ([#59](https://github.com/joaquin-p-olivera/finview-backend/pull/59))

## [1.5.0] - 10 Oct 2026

### Added

- Import statements by email: each user gets a forwarding address (`GET /api/v1/email-import`, e.g. `finview.import+TOKEN@gmail.com`, renewable with `POST /api/v1/email-import/token`) to forward their bank emails to, by hand or with a Gmail filter. `POST /api/v1/email-import/run`, called by an external cron with `X-Cron-Secret`, reads that Gmail inbox over IMAP, parses each PDF attachment like a web upload (it waits in pending review, marked `source: "email"`), keeps Gmail's forwarding confirmation code so the user can see it in the app, and deletes those emails; the PDF is never stored. Emails not sent to a `+TOKEN` address are left untouched and unread, so an existing Gmail account can be used. Password-protected PDFs and emails without a PDF show up as errors. Needs `EMAIL_IMPORT_ADDRESS`, `EMAIL_IMPORT_APP_PASSWORD`, `EMAIL_IMPORT_CRON_SECRET` and `sql/2026-10-05-email-import.sql` run on the database before deploying. ([#51](https://github.com/joaquin-p-olivera/finview-backend/pull/51))

### Changed

- Uploaded statements are parsed with Claude the same way as the monthly Itaú Apps Script: the PDF is sent as-is (no more page images for Groq, which mixed up the UYU and USD columns) and is never stored, only kept in memory while parsed. The review data comes with each transaction's category already resolved to the user's categories (`category_id`, `category_source: "ai"`), and the statement keeps the bank's official totals (`summary`) for the report. `POST /api/v1/statements/` accepts an optional `password` for protected PDFs, rejects a statement already confirmed for the same bank and period, lets a failed upload be retried, and a statement stuck in `processing` for more than 10 minutes becomes an error. The prompt asks for the billing period printed on the statement, so installment purchases (dated months earlier) no longer move `period_start`. Model configurable with `STATEMENT_PARSER_MODEL` (default `claude-sonnet-5`); needs `ANTHROPIC_API_KEY`. ([#49](https://github.com/joaquin-p-olivera/finview-backend/pull/49))

### Removed

- Groq and Gemini statement parsers, `GET /api/v1/statements/{id}/pdf`, the `UPLOAD_DIR`, `GROQ_API_KEY` and `GEMINI_API_KEY` settings, and the `google-generativeai`, `openai`, `pdf2image` and `Pillow` dependencies. ([#49](https://github.com/joaquin-p-olivera/finview-backend/pull/49))

## [1.4.0] - 4 Oct 2026

### Added

- Purchase analytics: `GET /api/v1/purchase/analytics?months=12` analyzes completed carts (dated in Uruguay time): spend per category per month and per cart, category totals, top products with how often they're bought, price changes (last price vs the previous one and vs the average), a personal inflation index built only from products bought in consecutive months, and the cheapest store for products bought in more than one. `GET /api/v1/purchase/analytics/products/{id}/prices` returns every price paid for a product. ([#45](https://github.com/joaquin-p-olivera/finview-backend/pull/45))
- Purchase products are categorized with Claude: `POST /api/v1/purchase/products/categorize` sends every product without a category (with the prices paid, the user's categories and already-categorized products as examples) and applies the answer, reusing existing categories or creating new ones (`created_by_ai`). It also fills the package size when the name says it, and stores suggestions the user confirms or dismisses (`POST /api/v1/purchase/products/{id}/dismiss-suggestion`): "same product as X" and short notes such as two very different prices. Completing a cart runs it in the background for the new products. Needs `ANTHROPIC_API_KEY` (and optionally `PURCHASE_AI_MODEL`, default `claude-opus-5-5`) and `sql/2026-10-05-purchase-ai-categorization.sql` run on the database before deploying. ([#44](https://github.com/joaquin-p-olivera/finview-backend/pull/44))
- Purchase products: every cart item now points to a product (`product_id`), found by its normalized name (case, accents and plurals ignored, so "Limones" is "Limon") or created on the fly. A product's category is copied to all of its items, so categorizing it once covers every purchase. New endpoints `GET /api/v1/purchase/products` (with times bought, prices and last store), `PUT /api/v1/purchase/products/{id}`, `POST /api/v1/purchase/products/{id}/merge`, and `POST /api/v1/purchase/products/link-items` to group the items bought before this change. `POST /api/v1/purchase/carts/{id}/items` accepts an optional `product_id`, and `PUT` on an item can clear its category with `category_id: null`. Needs `sql/2026-10-04-purchase-products.sql` run on the database before deploying. ([#43](https://github.com/joaquin-p-olivera/finview-backend/pull/43))
- MIT license (`LICENSE`). ([#42](https://github.com/joaquin-p-olivera/finview-backend/pull/42))
- `GET /api/v1/stats/statement-report?statement_id=` returns one confirmed statement (the latest by default) broken down by currency and category, with the same numbers as the monthly Itaú report email: signed totals per category, plus the bank's official total and the other charges (insurance, interest, fees) when the statement has them. `POST /api/v1/statements/external` accepts an optional `summary` with those official totals and stores it in `statements.raw_json`. Stats endpoints accept `?currency=UYU|USD` so pesos and dollars are no longer summed together. ([#41](https://github.com/joaquin-p-olivera/finview-backend/pull/41))
- Per-user list of supermarkets for carts: `GET/POST /api/v1/purchase/stores` and `PUT/DELETE /api/v1/purchase/stores/{id}`. `POST /api/v1/purchase/carts` now takes a `store_id` from that list or a `store_name`, which is matched ignoring case and added to the list when new, so every cart of the same store has the same name. Renaming a store renames its carts; deleting it keeps their name. Needs `sql/2026-10-03-purchase-stores.sql` run on the database before deploying. ([#39](https://github.com/joaquin-p-olivera/finview-backend/pull/39))

### Removed

- `Keep API awake` workflow: GitHub dropped most of its scheduled runs (about one every 3-4 hours instead of every 10 minutes), so the `/health` pings now come from an external cron service (cron-job.org) with the same Friday to Sunday 09:00-21:00 Uruguay schedule. ([#40](https://github.com/joaquin-p-olivera/finview-backend/pull/40))

## [1.3.0] - 3 Oct 2026

### Added

- `POST /api/v1/purchase/carts/{cart_id}/items` accepts an optional client-generated `id` (UUID). Sending the same id again returns the item already stored instead of adding it twice (409 if that id belongs to another cart). Unlike the in-memory `Idempotency-Key` cache, this also holds across API restarts, so the frontend can queue cart changes made without signal and retry them later. ([#35](https://github.com/joaquin-p-olivera/finview-backend/pull/35))

### Fixed

- The app no longer fails to start with SQLAlchemy 2.1 (`No module named 'psycopg'`): bare `postgresql://` database URLs are now pinned to the installed `psycopg2` driver, since SQLAlchemy 2.1 switched the default to psycopg 3. ([#34](https://github.com/joaquin-p-olivera/finview-backend/pull/34))

### Changed

- Bump `SQLAlchemy` from 2.0.52 to 2.1.1. ([#21](https://github.com/joaquin-p-olivera/finview-backend/pull/21))
- Bump `openai` requirement from `>=1.0.0` to `>=3.19.2`. ([#18](https://github.com/joaquin-p-olivera/finview-backend/pull/18))
- Bump `bcrypt` requirement from `>=4.0.1` to `>=5.0.0`; passwords are now explicitly truncated to bcrypt's 72-byte limit, since bcrypt 5 raises on longer ones instead of truncating them, so login and sign-up with long passwords keep working. ([#14](https://github.com/joaquin-p-olivera/finview-backend/pull/14))

## [1.2.0] - 30 Sep 2026

### Added

- `Keep API awake` workflow (`.github/workflows/keep-alive.yml`) that pings `/health` every 10 minutes on Fridays, Saturdays and Sundays from 09:00 to 21:00 (Uruguay time) so the Render free instance doesn't sleep, and `/health` now also answers `HEAD`. ([#29](https://github.com/joaquin-p-olivera/finview-backend/pull/29))
- Writes (`POST`, `PUT`, `PATCH`, `DELETE`) accept an `Idempotency-Key` header: a retry with the same key within 10 minutes gets the original response instead of running again, so the frontend can safely retry a write whose response was lost (e.g. adding a product to a cart). ([#29](https://github.com/joaquin-p-olivera/finview-backend/pull/29))

### Fixed

- A request no longer fails with a 500 when its pooled database connection was closed while the API sat idle: the database engine now checks pooled connections before use (`pool_pre_ping`), recycles them, uses a connect timeout and TCP keepalives. ([#29](https://github.com/joaquin-p-olivera/finview-backend/pull/29))

## [1.1.1] - 30 Sep 2026

### Fixed

- `GET /api/v1/purchase/stats` no longer fails with a 500 (`text` was used without being imported in the by-month query), so purchase stats show real data again; months are now returned oldest first. ([#28](https://github.com/joaquin-p-olivera/finview-backend/pull/28))

## [1.1.0] - 30 Sep 2026

### Changed

- The production deploy workflow (`Deploy to Render`, `.github/workflows/deploy.yml`) is now manual-only: it no longer runs on every push to `master` and is started by hand from the Actions tab (`workflow_dispatch`), as in trip-trace-api. ([#25](https://github.com/joaquin-p-olivera/finview-backend/pull/25))
- Bumped `pydantic` from 2.13.4 to 2.13.5. ([#17](https://github.com/joaquin-p-olivera/finview-backend/pull/17))
- Bumped `uvicorn` from 0.52.4 to 0.54.0. ([#16](https://github.com/joaquin-p-olivera/finview-backend/pull/16))
- Bumped `alembic` from 1.19.1 to 1.20.0. ([#19](https://github.com/joaquin-p-olivera/finview-backend/pull/19))
- Bumped `psycopg2-binary` from 2.9.12 to 2.9.13. ([#20](https://github.com/joaquin-p-olivera/finview-backend/pull/20))
- Bumped `pymysql` from 1.2.0 to 1.2.3. ([#22](https://github.com/joaquin-p-olivera/finview-backend/pull/22))
- Raised the minimum `pillow` version from 10.0.0 to 12.3.0. ([#15](https://github.com/joaquin-p-olivera/finview-backend/pull/15))

## [1.0.0] - 30 Sep 2026

### Added

- CI: every PR to `develop` or `master` now runs `API Checks / check` (`.github/workflows/checks.yml`) — installs `requirements.txt` on Python 3.12, compiles every module and imports `app.main` with dummy `DATABASE_URL`/`SECRET_KEY`, so a broken import or dependency fails the PR instead of the deploy. Also runnable by hand, and reused by the deploy workflow. ([#13](https://github.com/joaquin-p-olivera/finview-backend/pull/13))
- Configured Dependabot (pip + github-actions), monthly, opening its PRs against `develop`. ([#13](https://github.com/joaquin-p-olivera/finview-backend/pull/13))
- Added an automatic backport: when `master` gets something `develop` doesn't have (e.g. a hotfix merged straight to `master`), a PR bringing it back into `develop` is opened (`.github/workflows/backport-to-develop.yml`). ([#13](https://github.com/joaquin-p-olivera/finview-backend/pull/13))

### Changed

- Deploys to Render now go through GitHub Actions (`.github/workflows/deploy.yml`) instead of Render's own auto-deploy: every push to `master` runs the checks first and, only if they pass, deploys that exact commit through Render's deploy hook (`ref` parameter). It can also be run by hand (`workflow_dispatch`) to deploy any branch's current commit — deploying anything other than `master` requires confirming with `confirm_non_master: 'yes'`, a guard against an accidental non-master deploy to production. Requires a `RENDER_DEPLOY_HOOK_URL` repo secret and disabling Render's Auto-Deploy setting (both set up outside this repo). ([#13](https://github.com/joaquin-p-olivera/finview-backend/pull/13))
