# Advanced Expense Tracker

[![CI](https://github.com/ritzjosh08-wq/advanced-expense-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/ritzjosh08-wq/advanced-expense-tracker/actions/workflows/ci.yml)
![Python 3.15](https://img.shields.io/badge/python-3.15-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React 19](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)

A full-stack personal-finance app for students and employees: import a bank statement, see
where the money went, set budgets, and get a **forecast of next month's spending**, **unusual
expenses** and a **savings plan** worked out from your own data.

### 🔗 [Live demo → ritvik-expense-web.onrender.com](https://ritvik-expense-web.onrender.com)

Click **Explore the live demo** on the login page. It opens a shared account with eight months
of realistic sample data, with no sign-up needed. You can also register your own account.

> **First load can take up to a minute.** The API runs on Render's free tier, which sleeps after
> 15 minutes without traffic; the login page wakes it up in the background. After that, it's fast.

| | |
|---|---|
| ![Login page](docs/screenshots/login.jpg) | ![Overview](docs/screenshots/overview.jpg) |
| ![Charts](docs/screenshots/charts.jpg) | ![Spending by category, detail view](docs/screenshots/category-detail.jpg) |
| ![Next month forecast](docs/screenshots/forecast-detail.jpg) | ![Savings plan](docs/screenshots/savings-detail.jpg) |

## Features

- **Accounts:** register with title, name and employee/student; Argon2-hashed passwords and JWT
  login; every user sees only their own data
- **Forgot password:** emails a single-use reset link (valid 30 minutes); resetting signs out
  every other session
- **Expenses:** add, edit, delete and filter by category and date range; export to CSV
- **Statement import:** PDF bank statements, CSV, and Quicken / Microsoft Money exports
  (QIF, `.mif`, OFX/QFX), with a preview, automatic categories, and duplicates and income skipped.
  A short results reveal follows (the total counts up and each category lands as a card);
  Esc skips it, sound is off unless you turn it on, and it stays still with reduced motion.
  Category icons and lines live in `frontend/src/config/importReveal.js`
- **Overview dashboard:** summary cards, a category donut chart and a monthly line chart with
  the forecast (Recharts); click any card for an enlarged detail view with tables and explanations
- **Design:** frosted-glass panels over a slowly drifting aurora; text meets WCAG AA contrast,
  and the motion stops for people who ask for reduced motion
- **Every currency:** record expenses in any of the 156 ISO 4217 currencies in circulation.
  Each one is converted to your base currency at the exchange rate on its own date, and you
  can switch the base currency at any time (everything is converted again). Imports find the
  statement's currency themselves
- **Budgets:** a monthly limit per category, with "close to limit" (80%) and "over budget" alerts
- **Data science** (scikit-learn and statsmodels; see [the analysis notebook](notebooks/analysis.ipynb)):
  - *Auto-categorise:* TF-IDF + logistic regression predicts the category from the note, even
    bank-statement spellings like `SAINSBURYS S/MKT 2041`; a cross-validated model report shows
    accuracy, F1, a confusion matrix and the words behind each category
  - *Forecast:* next month's spending with 80% and 95% prediction intervals, from whichever of
    trend, average or exponential smoothing wins a backtest, compared with a naive forecast
  - *Anomaly detection:* an IsolationForest flags unusually large expenses and says why
  - *Spending persona:* KMeans clusters learned from a synthetic population
  - *Savings plan:* income minus forecast, plus category-by-category cut-backs
- **Engineering:** Alembic migrations, Docker Compose, a Render Blueprint, 193 pytest tests and
  GitHub Actions CI

## Architecture

```mermaid
flowchart LR
    user(["👤 Browser"])

    subgraph render["Render (free tier)"]
        web["<b>Static site</b><br/>React 19 · Vite · Tailwind 4"]
        api["<b>Web service (Docker)</b><br/>FastAPI · SQLAlchemy 2 · Pydantic v2<br/>runs alembic upgrade head on start"]
    end

    db[("<b>Neon</b><br/>PostgreSQL")]
    smtp["SMTP server<br/>(password-reset email)"]
    gh["GitHub<br/>main branch"]
    ci["GitHub Actions<br/>pytest · alembic check · lint · build"]

    user -- "HTTPS" --> web
    user -- "REST + JWT" --> api
    api -- "psycopg 3 · SSL" --> db
    api -. "optional" .-> smtp
    gh -- "push" --> ci
    gh -- "auto-deploy" --> render
```

Inside the API, each router (`auth`, `expenses`, `categories`, `stats`, `budgets`, `insights`)
calls functions in `crud.py`. Models live in `models.py`, request and response schemas in
`schemas.py`, the models in `ml.py`, and statement parsing in `importer.py`.

## Tech stack

| Layer | Tools |
|---|---|
| Frontend | React 19, React Router, Vite, Tailwind CSS 4, Recharts, Motion, canvas-confetti, oxlint |
| Backend | Python 3.15, FastAPI, SQLAlchemy 2, Pydantic v2, Alembic, PyJWT, pwdlib (Argon2), pypdf |
| Data / ML | scikit-learn (TF-IDF, logistic regression, IsolationForest, KMeans), statsmodels (OLS, ETS), pandas, NumPy, joblib, Jupyter |
| Database | PostgreSQL (Neon in production, local Postgres or Docker in development) |
| Testing | pytest with a separate test database, FastAPI `TestClient`, dependency overrides |
| DevOps | Docker, Docker Compose, Render Blueprint (`render.yaml`), GitHub Actions |

## Run it locally

### Option A: Docker (one command)

```bash
docker compose up --build
```

Open http://localhost:3000 (API docs at http://localhost:8000/docs). The database lives in the
`db-data` volume, and migrations run automatically when the API starts. For anything beyond
local use, set `SECRET_KEY` and `POSTGRES_PASSWORD` in a `.env` file next to
`docker-compose.yml`.

### Option B: Manual setup

Requires Python 3.15, Node 24 and PostgreSQL 14+.

**1. Databases**

```bash
createdb expense_tracker
createdb expense_tracker_test
```

**2. Backend** (http://localhost:8000, interactive docs at `/docs`)

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then edit DATABASE_URL, TEST_DATABASE_URL and SECRET_KEY
alembic upgrade head   # create / update the tables
fastapi dev app/main.py
```

**3. Frontend** (http://localhost:5173)

```bash
cd frontend
npm install
npm run dev
```

Set `VITE_API_URL` (see `frontend/.env.example`) if the API isn't on `http://localhost:8000`.

**4. Optional: sample data.** Fill a demo account with eight months of expenses, budgets and an
income through the API:

```bash
cd backend
DEMO_PASSWORD='choose-a-long-password' python scripts/seed_demo.py http://localhost:8000
```

Add `DEMO_EMAIL=demo.recruiter@example.com` to `backend/.env` to get the one-click demo
button on the login page.

**Upgrading a database created from the old `database/schema.sql`:** it already has the first
migration's tables, so mark it once and then upgrade:

```bash
alembic stamp 0001_initial
alembic upgrade head
```

After changing `app/models.py`, create a migration with
`alembic revision --autogenerate -m "describe the change"`.

## Tests and CI

```bash
cd backend
pytest
```

The tests use `TEST_DATABASE_URL` and drop and recreate its tables. In `frontend/`,
`npm run lint` and `npm run build` check and bundle the app.

[GitHub Actions](.github/workflows/ci.yml) runs on every push and pull request:

- **Backend:** starts a Postgres 17 service container, applies every migration to an empty
  database, runs `alembic check` (fails if `models.py` and the migrations disagree), then pytest
- **Frontend:** `npm ci`, oxlint (warnings fail the build) and the production build

## Deployment

The app is deployed from [`render.yaml`](render.yaml), a Render Blueprint, with a free
[Neon](https://neon.tech) Postgres database:

1. Create a Neon project and copy its direct (non-pooled) connection string.
2. In Render: **New → Blueprint**, pick this repo, paste the connection string as
   `DATABASE_URL`, and apply. `SECRET_KEY` is generated by Render.
3. Every push to `main` redeploys both services; the API migrates the database on start.

**Demo account:** with `DEMO_EMAIL` set on the API (it's in `render.yaml`), create the demo
account once by running the seed script against the live API. The password is random and
never needed again, because visitors (and the script) use the demo login:

```bash
cd backend
DEMO_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')" \
  python scripts/seed_demo.py https://ritvik-expense-api.onrender.com
```

To reset the demo data later, run the same script without `DEMO_PASSWORD`.

## Environment variables

| Variable | Where | Purpose |
|---|---|---|
| `DATABASE_URL` | backend | Database URL; `postgresql://…` from Neon/Render is accepted |
| `TEST_DATABASE_URL` | backend | Separate database for pytest (name must contain `test`) |
| `SECRET_KEY` | backend | Secret used to sign JWTs |
| `CORS_ORIGINS` | backend | Comma-separated allowed frontend origins (default `http://localhost:5173`) |
| `FRONTEND_URL` | backend | Address used in emailed links (default `http://localhost:5173`) |
| `DEMO_EMAIL` | backend | Optional: email of the shared demo account; enables the one-click demo login |
| `MODEL_DIR` | backend | Optional: folder for saved category models (default: the system temp folder) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_SECURITY` | backend | Mail server for password-reset emails (see below) |
| `VITE_API_URL` | frontend | Base URL of the API, baked in at build time (default `http://localhost:8000`) |

## API

All endpoints except `/`, `/auth/register`, `/auth/login`, `/auth/demo`, the password-reset
endpoints and `/categories` need an `Authorization: Bearer <token>` header. Full interactive
docs: [`/docs`](https://ritvik-expense-api.onrender.com/docs).

| Method | Path | Description |
|---|---|---|
| GET, HEAD | `/` | Health check |
| POST | `/auth/register` | Create an account (`{title, first_name, last_name, occupation, email, password}`) |
| POST | `/auth/login` | Form fields `username`, `password` → `{access_token}` |
| GET | `/auth/demo` | `{enabled}`: whether the demo login is available |
| POST | `/auth/demo` | Log in to the demo account → `{access_token}` (404 when disabled) |
| GET | `/auth/me` | Current user |
| PATCH | `/auth/me` | Update your settings (`{monthly_income, base_currency}`); a new base currency converts all your data |
| POST | `/auth/forgot-password` | `{email}` → emails a reset link if the account exists |
| POST | `/auth/reset-password` | `{token, password}` → sets a new password |
| GET | `/categories` | All category names |
| GET | `/expenses` | List expenses, newest first |
| GET | `/expenses/export` | Download expenses as CSV |
| GET | `/expenses/{id}` | One expense |
| POST | `/expenses` | Create (`{amount, category, note?, expense_date?}`) |
| PATCH | `/expenses/{id}` | Update any of those fields (`note: null` clears the note) |
| DELETE | `/expenses/{id}` | Delete |
| POST | `/expenses/import` | Upload a statement (`file`: CSV, PDF, QIF/MIF, OFX/QFX); `?dry_run=true` previews without saving; `?currency=EUR` sets the file's currency if it isn't found in the file |
| GET | `/stats/summary` | Total, count and average |
| GET | `/stats/by-category` | Total, count and share per category |
| GET | `/stats/monthly` | Total and count per month |
| GET | `/budgets` | Your budgets |
| PUT | `/budgets` | Create or update a budget (`{category, amount}`) |
| DELETE | `/budgets/{id}` | Delete a budget |
| GET | `/budgets/status` | Spending vs. each budget; `?month=YYYY-MM` (default: this month) |
| GET | `/ml/categorise` | `?note=Tesco` → predicted category and confidence |
| GET | `/ml/forecast` | Next month's predicted spending, 80% / 95% intervals and the backtest |
| GET | `/ml/anomalies` | Unusually large expenses with reasons (`?limit=`, up to 100) |
| GET | `/ml/model-report` | Cross-validated accuracy of the category model on your labels |
| GET | `/ml/persona` | Your spending persona and how you compare with it |
| GET | `/ml/savings` | Next month's savings plan |
| GET | `/currencies` | Every supported currency with its decimal places |
| GET | `/currencies/rate` | Exchange rate on a day (`?source=EUR&target=GBP&on=2026-12-01`; target defaults to your base currency) |

`/expenses`, `/expenses/export` and every `/stats/*` endpoint accept the same optional
query filters: `category`, `start_date`, `end_date` (ISO dates, inclusive).

## How the data science works

The models live in [backend/app/analytics/](backend/app/analytics/) and are measured in
[notebooks/analysis.ipynb](notebooks/analysis.ipynb) on a seeded, synthetic, multi-currency
dataset (300 people, 116k expenses). The original plain-Python models in
[backend/app/ml.py](backend/app/ml.py) remain as baselines and as fallbacks for small data.

- **Auto-categorise** (`categoriser.py`): TF-IDF over words, word pairs and 3-5 character
  pieces of words, then logistic regression. It learns from a built-in list of UK merchants and
  from your own labelled expenses, which count six times as much, so your corrections win after
  two or three examples. Each user's fitted model is saved with joblib and reused until their
  labels change. `GET /ml/model-report` runs stratified 5-fold cross-validation on your labels
  against the previous Naive Bayes model and a most-common-category baseline. On statement-style
  synthetic notes: 98.8% accuracy and 0.83 macro-F1 (Naive Bayes 0.80, baseline 0.08).
- **Forecast** (`forecasting.py`): candidates are an OLS trend over the last 6 full months, their
  average, and damped Holt exponential smoothing (statsmodels ETS, from 10 months). A
  rolling-origin backtest forecasts each recent month two steps ahead (next month is two steps
  past the last full month); the lowest mean absolute error wins, and the result is compared
  with a naive "same as last month" forecast. The 80% / 95% ranges are statsmodels' prediction
  intervals. Synthetic result: about 10% MAPE vs 12% for naive, better than naive for 88% of people.
- **Anomalies** (`anomalies.py`): an IsolationForest over log amount, ratio to the category
  median, robust z-score, how often the merchant appears and whether it was paid in another
  currency. An expense is shown when the forest isolates it (1% contamination) *and* it is at
  least 1.5x the category's usual amount, with its reasons. Precision on planted anomalies:
  0.45 vs 0.17 for the earlier z-score rule, at 96% recall. Under 30 expenses the z-score rule is used.
- **Spending persona** (`personas.py`): each person becomes 12 currency-free numbers (category
  shares, monthly spend, purchases a month, weekend and foreign-currency shares). KMeans (k=6,
  chosen by silhouette, 0.71) is fitted on 300 synthetic people from six archetypes, and you are
  matched to the nearest cluster.
- **Savings plan:** income minus next month's forecast is what you can save at your usual
  pace. Cut-backs compare each category's last two full months with its median month: if you
  have been spending more than usual, getting back to usual is the saving; otherwise flexible
  categories (entertainment, shopping, eating out…) get a 10% trim. Essentials are left alone.

To regenerate the data or the notebook (from the repository root):

```bash
backend/venv/bin/python backend/scripts/generate_synthetic.py --users 300 --out synthetic.csv
backend/venv/bin/pip install -r backend/requirements-notebook.txt
backend/venv/bin/python notebooks/build_notebook.py
```

## How currencies work

- **What is stored:** each expense keeps what you actually paid (`original_amount` and
  `currency`), the `exchange_rate` used, and `amount` in your base currency. Totals, charts,
  budgets and the forecast all add up `amount`, so they are always in one currency.
- **Exchange rates:** looked up for the expense's date (future dates use today's) and cached
  in the `exchange_rates` table, one row per currency per day relative to the euro, so one
  download covers every pair. Sources need no API key:
  [fawazahmed0/currency-api](https://github.com/fawazahmed0/exchange-api) (150+ currencies,
  daily since March 2024) and [Frankfurter](https://frankfurter.dev) (European Central Bank
  rates for about 30 major currencies, back to 1999). If no rate is available, the API answers
  503 and you can type the rate yourself.
- **Precision:** money is `Decimal` throughout, rounded to each currency's own decimal places
  (0 for JPY, 2 for GBP, 3 for KWD); an amount with more decimals than its currency allows is
  rejected.
- **Changing the base currency** converts every expense from its original amount at its own
  date's rate, and budgets and income at today's rate. It runs in one transaction: if a rate is
  missing, nothing changes.
- **Imports:** the statement's currency comes from an OFX `<CURDEF>`, a `Currency:` line, a
  header such as `Amount (USD)`, codes or symbols next to amounts (€, $, ¥…), or a per-row
  `Currency` column. You can override it in the preview. Decimal commas (`1.234,56`) are read too.
- **Existing data:** migration `0005` turned every expense entered before this feature into a
  GBP expense at a rate of 1, with amounts unchanged.

## Import formats

| Format | Notes |
|---|---|
| **PDF bank statement** | Text-based statements downloaded from online banking. The importer reads the Date / Description / Paid out / Paid in columns; scanned (image-only) PDFs can't be read. |
| **CSV** | See below. |
| **Quicken / Microsoft Money** | QIF exports (`.qif`). Microsoft Money exports with a `.mif` extension are read as QIF; OFX/QFX files from either program (or your bank) also work. Transfers between your own accounts are skipped. |

Try them with the files in [samples/](samples/).

**CSV columns:** the importer recognises common bank-export column names, such as `Date` /
`Transaction Date`, `Amount` or `Debit`/`Money Out` + `Credit`/`Money In`, `Description` /
`Memo` / `Payee`, and an optional `Category`. Dates like `2026-12-01`, `01/12/2026` (day first)
and `1 Dec 2026` are understood. With a single signed amount column, negative amounts are
expenses and positive ones (income) are skipped.

## Password-reset emails

Without `SMTP_HOST`, nothing is sent: the email, including its link, is printed in the API's
log, which is handy for development. To send real email, add your provider's SMTP settings to
`backend/.env` (or the API's environment on Render). For Gmail, for example:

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

## Project layout

```
backend/              FastAPI app (app/, models in app/analytics/), Alembic migrations
                      (alembic/), tests (tests/), demo data and synthetic data scripts (scripts/)
notebooks/            analysis.ipynb and the script that builds and runs it
frontend/             React single-page app
samples/              Example statements (CSV, PDF, QIF) for trying the import
docs/screenshots/     Images used in this README
.github/workflows/    CI pipeline
render.yaml           Render Blueprint (API + static site)
docker-compose.yml    Database + API + frontend in one command
database/             Legacy schema.sql / seed.sql (superseded by Alembic)
cli/                  The original JSON-file command-line version
```

The original command-line tracker still works on its own: `python3 cli/main.py` (stores data
in `cli/expenses.json`).

## Roadmap

- [x] Deployment (Render + Neon), CI, README
- [x] Radiant glassmorphism redesign with Recharts
- [x] Multi-currency support (every ISO 4217 currency, historical exchange rates)
- [x] Game-style "results reveal" after importing a statement
- [x] scikit-learn categoriser with a model report, statsmodels forecast with prediction
      intervals, IsolationForest anomalies, KMeans spending personas, analysis notebook
- [ ] "Ask your data" assistant using LLM tool calling
- [ ] UK Open Banking sync (TrueLayer sandbox)
