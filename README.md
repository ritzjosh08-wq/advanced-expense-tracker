# Advanced Expense Tracker

[![CI](https://github.com/ritzjosh08-wq/advanced-expense-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/ritzjosh08-wq/advanced-expense-tracker/actions/workflows/ci.yml)

A full-stack expense tracker: a **FastAPI + PostgreSQL** REST API with JWT auth, a
**React + Vite + Tailwind** dashboard, and the original command-line version.

## Features

- Register with title, first and last name, employee/student and email; log in with email and
  password (Argon2 hashing, JWT bearer tokens)
- **Forgot password:** emails a single-use reset link (valid 30 minutes) to the registered
  address; resetting logs out every other session
- Every user sees only their own data
- Add, edit and delete expenses; categories are created on the fly
- Filter by category and date range; summary cards follow the filters
- **Overview:** click any card (spending by category, monthly spending, next month forecast,
  unusual expenses, savings plan) to open an enlarged, detailed view with tables and explanations
- **Charts:** pie chart by category and a monthly line chart, with hover details
- **Budgets:** a monthly limit per category, with "close to limit" (80%) and "over budget" alerts
- **Import:** bank statements as **PDF** or **CSV**, and **Quicken / Microsoft Money** exports
  (QIF, including `.mif` files) or OFX/QFX; preview, then import. Income and rows you already have
  are skipped
- **ML auto-categorise:** predicts the category from the note ("Tesco" → Food) while you type
  and during import, and learns from your own expenses
- **ML forecast + anomalies:** predicts next month's spending and flags unusually large expenses
- **Savings plan:** enter your monthly income and see how much you can save next month, plus
  category-by-category cut-backs (rent and bills are never suggested)
- Dark, high-contrast theme designed for long sessions
- Export the (filtered) expenses as CSV
- **Alembic** migrations and a **Docker Compose** setup that runs everything with one command
- 120 API and unit tests with pytest

## Project layout

```
backend/            FastAPI app (app/), Alembic migrations (alembic/) and pytest suite (tests/)
frontend/           React single-page app
samples/            Example statements (CSV, PDF, QIF) for trying the import
database/           Legacy schema.sql / seed.sql (superseded by Alembic)
cli/                Original JSON-file command-line tracker
docker-compose.yml  Database + API + frontend in one command
```

## Quick start with Docker

```bash
docker compose up --build
```

Open http://localhost:3000 (API docs at http://localhost:8000/docs). The database lives in
the `db-data` volume, and migrations run automatically when the API starts. For anything
beyond local use, set `SECRET_KEY` and `POSTGRES_PASSWORD` in a `.env` file next to
`docker-compose.yml`.

## Running without Docker

### 1. Database

Requires PostgreSQL 14+.

```bash
createdb expense_tracker
createdb expense_tracker_test
```

### 2. Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then edit DATABASE_URL, TEST_DATABASE_URL and SECRET_KEY
alembic upgrade head   # create / update the tables
fastapi dev app/main.py
```

**Upgrading a database created from `database/schema.sql`:** it already has the first
migration's tables, so mark it once and then upgrade:

```bash
alembic stamp 0001_initial
alembic upgrade head
```

After changing `app/models.py`, create a migration with
`alembic revision --autogenerate -m "describe the change"`.

The API runs on http://localhost:8000, with interactive docs at http://localhost:8000/docs.

Run the tests (they use `TEST_DATABASE_URL` and drop/recreate its tables):

```bash
cd backend
pytest
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Set `VITE_API_URL` (see `frontend/.env.example`) if the API
is not on `http://localhost:8000`. `npm run lint` and `npm run build` check and bundle the app.

### CLI (optional)

```bash
python3 cli/main.py
```

Stores expenses in `cli/expenses.json`; it is independent of the API.

## Environment variables

| Variable | Where | Purpose |
|---|---|---|
| `DATABASE_URL` | backend | SQLAlchemy URL of the main database |
| `TEST_DATABASE_URL` | backend | Separate database for pytest (name must contain `test`) |
| `SECRET_KEY` | backend | Secret used to sign JWTs |
| `CORS_ORIGINS` | backend | Comma-separated allowed frontend origins (default `http://localhost:5173`) |
| `FRONTEND_URL` | backend | Address used in emailed links (default `http://localhost:5173`) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_SECURITY` | backend | Mail server for password-reset emails (see below) |
| `VITE_API_URL` | frontend | Base URL of the API (default `http://localhost:8000`) |

## API

All endpoints except `/`, `/auth/register`, `/auth/login` and `/categories` need an
`Authorization: Bearer <token>` header.

| Method | Path | Description |
|---|---|---|
| GET | `/` | Health check |
| POST | `/auth/register` | Create an account (`{title, first_name, last_name, occupation, email, password}`) |
| POST | `/auth/login` | Form fields `username`, `password` → `{access_token}` |
| GET | `/auth/me` | Current user |
| PATCH | `/auth/me` | Update your profile (`{monthly_income}`) |
| POST | `/auth/forgot-password` | `{email}` → emails a reset link if the account exists |
| POST | `/auth/reset-password` | `{token, password}` → sets a new password |
| GET | `/categories` | All category names |
| GET | `/expenses` | List expenses, newest first |
| GET | `/expenses/export` | Download expenses as CSV |
| GET | `/expenses/{id}` | One expense |
| POST | `/expenses` | Create (`{amount, category, note?, expense_date?}`) |
| PATCH | `/expenses/{id}` | Update any of those fields (`note: null` clears the note) |
| DELETE | `/expenses/{id}` | Delete |
| GET | `/stats/summary` | Total, count and average |
| GET | `/stats/by-category` | Total, count and share per category |
| GET | `/stats/monthly` | Total and count per month |
| POST | `/expenses/import` | Upload a statement (`file`: CSV, PDF, QIF/MIF, OFX/QFX); `?dry_run=true` previews without saving |
| GET | `/budgets` | Your budgets |
| PUT | `/budgets` | Create or update a budget (`{category, amount}`) |
| DELETE | `/budgets/{id}` | Delete a budget |
| GET | `/budgets/status` | Spending vs. each budget; `?month=YYYY-MM` (default: this month) |
| GET | `/ml/categorise` | `?note=Tesco` → predicted category and confidence |
| GET | `/ml/forecast` | Next month's predicted spending |
| GET | `/ml/anomalies` | Unusually large expenses (`?limit=`, up to 100) |
| GET | `/ml/savings` | Next month's savings plan |

`/expenses`, `/expenses/export` and every `/stats/*` endpoint accept the same optional
query filters: `category`, `start_date`, `end_date` (ISO dates, inclusive).

## Password-reset emails

Without `SMTP_HOST`, nothing is sent: the email, including its link, is printed in the API's
terminal, which is handy for development. To send real email, add your provider's SMTP
settings to `backend/.env`. For Gmail, for example:

```
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=you@gmail.com
SMTP_PASSWORD=your-16-character-app-password
SMTP_FROM=Expense Tracker <you@gmail.com>
```

Gmail needs an [app password](https://myaccount.google.com/apppasswords) (with 2-step
verification on), not your normal password. Set `FRONTEND_URL` to wherever the website is
served so the link opens the right page.

## How the ML works

All three models are plain Python in [backend/app/ml.py](backend/app/ml.py), with no heavy
dependencies, and they retrain on each request (fast at personal-finance data sizes).

- **Auto-categorise:** a multinomial Naive Bayes classifier over the words in the note.
  It starts from a built-in list of well-known UK merchants ("tesco", "trainline",
  "netflix", …) and learns from your own labelled expenses, which count three times as
  much, so your corrections win. Suggestions under 50% confidence are not used.
- **Forecast:** a least-squares trend over up to the last 6 complete months (missing months
  count as £0), extrapolated to next month. With fewer than 3 months it uses the average.
  The current month is left out because it is still in progress.
- **Anomalies:** for each category with at least 5 expenses, an expense is flagged when its
  modified z-score (based on the median and the median absolute deviation, which outliers
  cannot skew) is at least 3.5 *and* it is at least 1.5× the typical amount.

- **Savings plan:** income minus next month's forecast is what you can save at your usual
  pace. Cut-backs compare each category's last two full months with its median month: if you
  have been spending more than usual, getting back to usual is the saving; otherwise flexible
  categories (entertainment, shopping, eating out…) get a 10% trim. Essentials are left alone.

## Import formats

| Format | Notes |
|---|---|
| **PDF bank statement** | Text-based statements downloaded from online banking. The importer reads the Date / Description / Paid out / Paid in columns; scanned (image-only) PDFs can't be read. |
| **CSV** | See below. |
| **Quicken / Microsoft Money** | QIF exports (`.qif`). Microsoft Money exports with a `.mif` extension are read as QIF; OFX/QFX files from either program (or your bank) also work. Transfers between your own accounts are skipped. |

Try them with the files in [samples/](samples/).

### CSV columns

The importer recognises common bank-export column names, such as `Date` / `Transaction Date`,
`Amount` or `Debit`/`Money Out` + `Credit`/`Money In`, `Description` / `Memo` / `Payee`, and an
optional `Category`. Dates like `2026-12-01`, `01/12/2026` (day first) and `1 Dec 2026` are
understood. With a single signed amount column, negative amounts are expenses and positive
ones (income) are skipped. Try it with [samples/bank-statement-example.csv](samples/bank-statement-example.csv).
