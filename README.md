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
| ![Charts](docs/screenshots/charts.jpg) | ![Light theme](docs/screenshots/light.jpg) |
| ![Markets: indices and watchlist](docs/screenshots/markets.jpg) | ![Portfolio](docs/screenshots/portfolio.jpg) |

## Features

- **Accounts:** register with title, name and employee/student; Argon2-hashed passwords and JWT
  login; every user sees only their own data
- **Forgot password:** emails a single-use reset link (valid 30 minutes); resetting signs out
  every other session
- **Expenses:** add, edit, delete and filter by category and date range; export to CSV
- **Statement import:** PDF bank statements, CSV, and Quicken / Microsoft Money exports
  (QIF, `.mif`, OFX/QFX), with a preview where you pick categories row by row or in bulk
  (rows keep the file's category, or start as Uncategorised); duplicates and income are skipped.
  A short results reveal follows (the total counts up and each category lands as a card);
  Esc skips it, sound is off unless you turn it on, and it stays still with reduced motion.
  Its timing lives in `frontend/src/config/importReveal.js`
- **Overview dashboard:** summary cards, a category donut chart and a monthly line chart with
  the forecast (Recharts); click any card for an enlarged detail view with tables
- **Design:** "Cognac Ledger": ink-brown and espresso by night, parchment and dark roast by
  day, one cognac accent. Light / Dark / System in the header (System by default, no flash on
  load). Colours are CSS-variable tokens used everywhere, charts included; every text colour
  meets WCAG AA in both modes, focus is always visible, and motion stops for people who ask for
  reduced motion. The other palettes considered are in [docs/theme-options.md](docs/theme-options.md)
- **Category icons:** every category has an icon, a colour and a few emoji
  ([config/categories.js](frontend/src/config/categories.js)), shown in the expense list,
  filters, the category field, budgets, chart legends, dashboard cards and the import reveal.
  Names match case-insensitively and through synonyms ("groceries" is Food); unknown ones get ✨.
  Click a category's icon in Budgets or the category details to pick your own icon or emoji
- **Fast:** the dashboard loads in one request (`GET /dashboard`), results are cached per user
  until your data changes, market data never holds up a page, and the first screen shows
  skeletons straight away (see [How it stays fast](#how-it-stays-fast))
- **Every currency:** record expenses in any of the 156 ISO 4217 currencies in circulation.
  Each one is converted to your base currency at the exchange rate on its own date, and you
  can switch the base currency at any time (everything is converted again). Imports find the
  statement's currency themselves
- **Budgets:** a monthly limit per category, with "close to limit" (80%) and "over budget" alerts
- **Data science** (scikit-learn and statsmodels; see [the analysis notebook](notebooks/analysis.ipynb)):
  - *Forecast:* next month's spending with 80% and 95% prediction intervals, from whichever of
    trend, average or exponential smoothing wins a backtest, compared with a naive forecast
  - *Anomaly detection:* an IsolationForest flags unusually large expenses and says why
    ("3.2× your usual Shopping spend (£24 avg)"); rent, bills and other fixed costs, recurring
    payments and anything you mark as **expected** (just once, or always for a merchant or
    category, with Undo) are left out
  - *Spending persona:* KMeans clusters learned from a synthetic population
  - *Savings plan:* income minus forecast, plus category-by-category cut-backs
- **Ask your data:** ask questions in plain English ("what were my biggest purchases this
  year?") and Claude answers from your own expenses through read-only, per-user tools. It is
  off until an Anthropic API key is set on the server (see below)
- **Bank sync:** connect a bank with Plaid (Sandbox by default) and pull in card and account
  spending with one click; nothing is added twice. Off until
  Plaid keys are set on the server (see below)
- **Markets:** an indices strip, stock search with autocomplete, price charts (1D to 5Y), a
  watchlist with sparklines that refreshes every minute while the tab is visible, and a
  portfolio: record buys and sells, and see holdings, average cost, unrealised and realised
  profit, today's change and allocation, totalled in your base currency. A Net worth card on
  the Overview shows the investments' value. US stock prices update in real time (Finnhub
  WebSocket) with a green/red flash; other prices come from Twelve Data (free keys, see below)
- **Engineering:** Alembic migrations, Docker Compose, a Render Blueprint, 330 pytest tests and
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

Inside the API, each router (`auth`, `expenses`, `categories`, `stats`, `budgets`, `insights`,
`assistant`, `banking`, `market`) calls functions in `crud.py` or its feature module
(`assistant.py`, `banking.py`, `market_data.py`, `portfolio.py`). Models live in `models.py`, request and response schemas in
`schemas.py`, the models in `ml.py`, and statement parsing in `importer.py`.

## Tech stack

| Layer | Tools |
|---|---|
| Frontend | React 19, React Router, Vite, Tailwind CSS 4, Recharts, Motion, canvas-confetti, oxlint |
| Backend | Python 3.15, FastAPI, SQLAlchemy 2, Pydantic v2, Alembic, PyJWT, pwdlib (Argon2), pypdf |
| Data / ML | scikit-learn (IsolationForest, KMeans), statsmodels (OLS, ETS), pandas, NumPy, joblib, Jupyter |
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
| `ANTHROPIC_API_KEY` | backend | Optional: switches on "Ask your data". Without it the assistant is off |
| `PLAID_CLIENT_ID`, `PLAID_SECRET` | backend | Optional: switch on bank sync (with `TOKEN_ENCRYPTION_KEY`) |
| `TOKEN_ENCRYPTION_KEY` | backend | Fernet key that encrypts stored bank tokens |
| `PLAID_ENV`, `PLAID_COUNTRY_CODES` | backend | Optional: `sandbox` (default) or `production`; countries offered in Link (default `GB`) |
| `ASSISTANT_MODEL`, `ASSISTANT_HOURLY_LIMIT` | backend | Optional: Claude model (default `claude-opus-5-5`) and questions per user per hour (default 20) |
| `TWELVE_DATA_API_KEY` | backend | Optional: live market data (quotes, charts, search). Without it, trades and holdings still work at your own trade prices |
| `MARKET_QUOTE_TTL`, `MARKET_REQUESTS_PER_MINUTE`, `MARKET_REQUESTS_PER_DAY`, `MARKET_RESERVED_PER_MINUTE` | backend | Optional: seconds a quote stays fresh (300) and the provider's request limits (8, 800; 3 kept for clicks) |
| `FINNHUB_API_KEY` | backend | Optional: real-time US stock prices over Finnhub's WebSocket (see "Live US prices"); without a Twelve Data key it also gives quotes, search and indices (no charts) |
| `MARKET_FETCH_TIMEOUT` | backend | Optional: seconds to wait for the market data provider (default 6) |
| `SLOW_REQUEST_MS` | backend | Optional: requests at least this slow are logged with their database time (default 500) |
| `RESULT_CACHE_SIZE` | backend | Optional: how many cached results (forecasts, stats, lists) to keep in memory (default 2000) |
| `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_RECYCLE` | backend | Optional: database connections kept open (5), extra under load (5), and seconds before a connection is replaced (300) |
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
| GET | `/categories/icons` | The icons you picked: `{category: emoji or "lucide:<name>"}` |
| PUT | `/categories/{name}/icon` | `{icon}`: an emoji or `lucide:<name>`; `null` goes back to the default |
| GET | `/dashboard` | Everything the dashboard shows first, in one request: expenses, summary, by-category, monthly, categories, budget status, forecast and savings (`?month=YYYY-MM` for budgets, plus the expense filters) |
| GET | `/expenses` | List expenses, newest first |
| GET | `/expenses/export` | Download expenses as CSV |
| GET | `/expenses/{id}` | One expense |
| POST | `/expenses` | Create (`{amount, category, note?, expense_date?}`) |
| PATCH | `/expenses/{id}` | Update any of those fields (`note: null` clears the note) |
| DELETE | `/expenses/{id}` | Delete |
| POST | `/expenses/import` | Upload a statement (`file`: CSV, PDF, QIF/MIF, OFX/QFX); `?dry_run=true` previews without saving; `?currency=EUR` sets the file's currency if it isn't found in the file; form field `categories` (`{"row": "Category"}`) applies the categories chosen in the preview |
| GET | `/stats/summary` | Total, count and average |
| GET | `/stats/by-category` | Total, count and share per category |
| GET | `/stats/monthly` | Total and count per month |
| GET | `/budgets` | Your budgets |
| PUT | `/budgets` | Create or update a budget (`{category, amount}`) |
| DELETE | `/budgets/{id}` | Delete a budget |
| GET | `/budgets/status` | Spending vs. each budget; `?month=YYYY-MM` (default: this month) |
| GET | `/ml/forecast` | Next month's predicted spending, 80% / 95% intervals and the backtest |
| GET | `/ml/anomalies` | Unusually large expenses with reasons (`?limit=`, up to 100) |
| POST | `/expenses/{id}/expected` | Mark as expected: `{scope: "this" \| "merchant" \| "category", label?}` |
| DELETE | `/expenses/{id}/expected` | Undo (`?scope=this\|merchant\|category\|all`, default all) |
| GET | `/insights/expected-rules` | Your "always expected" rules and essential categories |
| PUT | `/insights/expected-rules` | `{remove_rule_ids?, essential_categories?, reset_essential_categories?}` |
| GET | `/ml/persona` | Your spending persona and how you compare with it |
| GET | `/assistant/status` | Whether "Ask your data" is switched on (public) |
| POST | `/assistant/ask` | `{question, history}` → `{answer, tools_used}`; rate-limited per user |
| GET | `/banking/status` | Whether bank sync is on, sandbox or live, and your connections |
| POST | `/banking/connect` | → `{link_token}` for opening Plaid Link |
| POST | `/banking/link` | `{public_token, institution}` from Link → the saved connection |
| POST | `/banking/sync` | Import new spending from every connected bank |
| DELETE | `/banking/connections/{id}` | Disconnect a bank (synced expenses are kept) |
| GET | `/ml/savings` | Next month's savings plan |
| GET | `/currencies` | Every supported currency with its decimal places |
| GET | `/market/status` | Whether market data is on, the provider, whether US prices are streaming live, and whether the US market is open |
| WebSocket | `/market/live` | Real-time US prices for your watchlist and portfolio (see "Live US prices") |
| GET | `/market/indices` | FTSE 100, S&P 500, NASDAQ, Dow, NIFTY 50, SENSEX, Nikkei 225 and DAX, each through an ETF that tracks it |
| GET | `/market/search` | `?q=apple` → matching stocks and ETFs |
| GET | `/market/quote/{symbol}` | Price, change, day range, volume, currency, market open/closed, and when it was fetched |
| GET | `/market/history/{symbol}` | `?range=1D\|1W\|1M\|6M\|1Y\|5Y` → closing prices |
| GET, POST | `/market/watchlist` | Your watchlist with quotes; add `{symbol, name?}` |
| DELETE | `/market/watchlist/{symbol}` | Remove from the watchlist |
| GET, POST | `/market/trades` | Your trades; record `{symbol, side, quantity, price, fees, currency, trade_date}` |
| DELETE | `/market/trades/{id}` | Delete a trade (refused if a later sale relies on it) |
| GET | `/market/portfolio` | Holdings, value, profit/loss, today's change and allocation; totals in your base currency |
| GET | `/currencies/rate` | Exchange rate on a day (`?source=EUR&target=GBP&on=2026-12-01`; target defaults to your base currency) |

`/expenses`, `/expenses/export`, `/dashboard` and every `/stats/*` endpoint accept the same optional
query filters: `category`, `start_date`, `end_date` (ISO dates, inclusive).

## How the data science works

The models live in [backend/app/analytics/](backend/app/analytics/) and are measured in
[notebooks/analysis.ipynb](notebooks/analysis.ipynb) on a seeded, synthetic, multi-currency
dataset (300 people, 116k expenses). The original plain-Python models in
[backend/app/ml.py](backend/app/ml.py) remain as baselines and as fallbacks for small data.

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
  Plain rules then drop what isn't really a surprise: essential categories (Rent, Mortgage,
  Bills, Phone, Subscriptions, Education, Insurance, Loans; editable per user), recurring
  payments (same merchant, amount within 15%, weekly/fortnightly/monthly, at least twice),
  expenses with too little history (under 5 others in the category or under 60 days), and
  anything marked as expected. Each expense is compared with the same merchant first (3+
  earlier payments), else its category.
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

## How "Ask your data" works

[backend/app/assistant.py](backend/app/assistant.py) sends the question to Claude (Opus 5.5
by default) with six tools: `spending_summary`, `monthly_totals`, `find_expenses`,
`budget_status`, `forecast_next_month` and `unusual_expenses`. Each is a thin wrapper around an
existing, read-only crud or analytics function.

- **No raw SQL:** Claude only chooses a tool and its arguments (validated with strict schemas).
  The server runs the query, always with the logged-in user's id, which never comes from the
  model, so a question can only reach that user's own expenses.
- **Bounded:** at most 6 rounds of tool calls per question, 500-character questions, the last
  10 turns of history, and a per-user hourly limit (`ASSISTANT_HOURLY_LIMIT`, default 20).
- **Off by default:** without `ANTHROPIC_API_KEY` the Ask tab explains that it isn't switched
  on, and `/assistant/ask` returns 503. The key lives only in the server's environment.
- **Tested without the network:** [tests/test_assistant.py](backend/tests/test_assistant.py)
  replaces the client with a fake that plays back scripted tool calls, and checks user
  scoping, parallel tool calls, bad tool input, the round cap, refusals and the rate limit.

To switch it on locally, put a key in `backend/.env` (create one at
[platform.claude.com](https://platform.claude.com) → API keys); on Render, add
`ANTHROPIC_API_KEY` to the API service's environment. Questions and the figures needed to
answer them are sent to Anthropic's API.

## How bank sync works

[backend/app/banking.py](backend/app/banking.py) uses [Plaid](https://plaid.com) (Sandbox by
default) to read card and account transactions from UK banks.

1. **Connect:** the Import tab asks the API for a Plaid Link token, made for the logged-in
   user's id (no personal details are sent), and opens Plaid Link with it.
2. **Sign in at the bank:** in the Sandbox, pick any bank and sign in with `user_good` /
   `pass_good`. UK banks use OAuth, which opens in a pop-up.
3. **Save the connection:** Link returns a one-time public token. The API swaps it for an
   access token and stores that encrypted (Fernet, `TOKEN_ENCRYPTION_KEY`) in
   `bank_connections`. Access tokens never reach the browser.
4. **Sync:** Plaid's cursor-based `/transactions/sync` returns only what is new since the
   last sync (the first one reaches back 90 days). Posted money going out becomes expenses;
   money in and pending transactions are skipped. New expenses start as Uncategorised,
   foreign currencies are converted, and the same results reveal plays.
   The cursor moves on only once the expenses are saved, and paging restarts if the bank's
   data changes midway, as Plaid asks.

**No duplicates:** each synced expense keeps Plaid's transaction id in `external_id`
(unique per user), and rows that match an expense uploaded from a statement (same date,
amount, currency and description) are skipped. Disconnecting removes the connection at Plaid
and deletes the token but keeps the expenses.
[tests/test_banking.py](backend/tests/test_banking.py) runs the whole flow against a fake
Plaid, with no network or keys.

To switch it on: sign up at [dashboard.plaid.com](https://dashboard.plaid.com) (Sandbox is
free and self-serve), copy the client id and Sandbox secret, and set `PLAID_CLIENT_ID`,
`PLAID_SECRET` and `TOKEN_ENCRYPTION_KEY` on the API. No redirect URI is needed for desktop
browsers. Make the key with:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

If Link says a country isn't enabled for your Plaid account, set `PLAID_COUNTRY_CODES=US`.

## How markets work

- **One provider interface** ([market_data.py](backend/app/market_data.py)): quotes, price
  history and symbol search. Twelve Data is used when `TWELVE_DATA_API_KEY` is set. Without
  it, Finnhub (`FINNHUB_API_KEY`, the same key as the live stream) gives quotes, search and
  the indices strip, but no charts: its free plan has no price history, so the chart and the
  watchlist sparklines are hidden. Keys stay on the server.
- **Cache first:** every answer is stored in `market_cache` (quotes 5 minutes, charts 5 minutes
  to a day depending on the range, searches a day). A per-minute and per-day request budget
  matches the free plan (8 a minute, 800 a day); background loads leave 3 a minute free so a
  chart someone clicks on still loads. Market data never holds up a page: older cached data is
  returned at once, marked as delayed with its "last updated" time, while a background thread
  refreshes it (once per item, however many people ask). Only data never fetched before is
  fetched during the request, with a 6-second limit.
- **Indices through ETFs:** free plans don't include index data, so each index is shown
  through a US-listed ETF that tracks it (SPY for the S&P 500, EWU for the UK, INDY for the
  NIFTY 50, and so on); the ETF is named under each price. The free plan covers US stocks and
  ETFs; London listings quoted in pence are converted to pounds.
- **Portfolio maths** ([portfolio.py](backend/app/portfolio.py)): trades are replayed in date
  order with the average-cost method. A buy adds its cost and fees; a sale books
  `(price - average cost) x quantity - fees` as realised profit. A sale larger than the shares
  held on that date, or deleting a buy a later sale relies on, is refused. Each holding stays in
  its own currency; totals are converted to your base currency at today's rate. Without a key,
  holdings are valued at the last trade price.
- **Tested without the network:** [tests/test_market.py](backend/tests/test_market.py) uses a
  fake provider and a mocked HTTP transport.

### Live US prices

US stocks in anyone's watchlist or portfolio get real-time prices from Finnhub's free
WebSocket ([market_stream.py](backend/app/market_stream.py)); Twelve Data still does
search, charts, indices and everything outside the US.

- **One upstream connection** for the whole API, opened at start-up when `FINNHUB_API_KEY`
  is set. It subscribes to the US symbols across all watchlists and portfolios (at most 50,
  the ones the most people follow first) and re-subscribes whenever a watchlist or trade
  changes. If it drops, it reconnects after 1, 2, 4 … up to 60 seconds.
- **Browsers** connect to `/market/live` and send their sign-in token as the first message,
  never in the URL. They then send the symbols they want; only US symbols in that person's
  own watchlist or portfolio are streamed, at most one update per symbol per second. The
  Origin header must be one of `CORS_ORIGINS`. The Finnhub key never leaves the server.
- **The day's change:** Finnhub's stream sends only trade prices, so the previous close (and
  the last price, shown before the first trade arrives) comes from Finnhub's REST quote with the
  same key: once per symbol after midnight and again at the open, New York time, spaced out to
  stay within the free plan's limits.
- **The REST quotes stay fresh too:** the latest prices are written into the quote cache
  every 30 seconds.
- **In the app**, the watchlist, the stock page, portfolio values and the Net worth card
  update as trades happen, each change flashing green or red (no flash with reduced motion).
  The stock page's 1D chart grows with each trade. The socket is open only while one of
  those is on screen, and pauses when the browser tab is hidden. A badge shows **Live**,
  **Delayed** (no stream: cached quotes, as before) or **Market closed** (the last close).
- **Tested without the network:** [tests/test_market_stream.py](backend/tests/test_market_stream.py)
  fakes the Finnhub connection and covers sign-in, symbol permissions, throttling,
  reconnecting and the fallback.

| Market | Prices |
| --- | --- |
| US stocks and ETFs (NYSE, Nasdaq) | Live while the market is open, with `FINNHUB_API_KEY` |
| Indices strip (ETFs that track each index) | Delayed (Twelve Data, about 5 minutes) |
| London and other non-US listings | Delayed (Twelve Data) |

**US market hours in UK time:** 14:30 to 21:00, Monday to Friday. For a few weeks each
March and in late October/early November, the US and UK change their clocks on different
dates, and the hours are 13:30 to 20:00. Closed on US holidays (Thanksgiving, Christmas
Day, and others).

Market data may be delayed and is for information only, not financial advice.

## How it stays fast

Measured on the live site (Render free plan, Neon) with the demo account and a warm server,
before and after the speed work:

| | Before | After |
|---|---|---|
| Login (demo) | 100–1,360 ms | 85–145 ms (one Argon2 check per login) |
| First content after login | ~3.9 s (a "Loading…" line until every request finished) | ~0.1 s (header, tabs and skeletons) |
| Dashboard data ready after login | ~3.9 s (14 parallel requests, gated by the slowest) | ~0.3 s (one request, prefetched during login); ~1.4 s the first time after a deploy |
| Slowest API call | `/ml/anomalies` 2,100 ms on every load | 134 ms (cached until your data changes) |
| All dashboard API calls in parallel | 3,560 ms | 310 ms |
| `/dashboard` response on the wire | 14 responses, 50 KB uncompressed for the list alone | 6.6 KB (gzip) |
| JavaScript before the login page works | 89 KB gzipped | 98 KB (adds TanStack Query) |
| Dashboard's own JavaScript | 145 KB gzipped (charts included) | 13 KB; charts, Markets, import, assistant and detail views load when shown |

- **Measure first:** every response has a `Server-Timing` header (app time, database time and
  query count; visible in the browser's Network tab) and requests over `SLOW_REQUEST_MS` are
  logged ([timing.py](backend/app/timing.py)).
- **One request:** `GET /dashboard` returns the list, stats, budgets, forecast and savings
  together; the slower model results (anomalies, persona) and market data load on their own
  and never hold the page up.
- **Results cache** ([cache.py](backend/app/cache.py), [results.py](backend/app/results.py)):
  forecasts, anomalies, persona, savings, stats and lists are kept per user. Each user has a
  `data_version` that goes up in the same transaction as any change to their expenses,
  budgets, income or base currency, so a cached answer is never out of date.
- **Database:** an index on `(user_id, expense_date)` and on `category_id`; connections are
  checked and recycled before Neon closes them; every endpoint runs 1–4 queries.
- **Frontend:** TanStack Query shows cached data at once and refreshes in the background, and
  sends identical requests only once; the signed-in user is kept in `localStorage`, so a
  reload renders immediately while `/auth/me` checks it.

**Cold starts.** The free Render plan stops the API after 15 idle minutes; the next visit
waits about a minute while it starts, and the app says "Waking up the server…" meanwhile.
To avoid the wait, a GitHub Actions workflow
([keep-alive.yml](.github/workflows/keep-alive.yml)) calls `GET /` every 10 minutes, free
for a public repository. Notes:

- Running around the clock uses about 744 of the workspace's 750 free Render hours a month,
  so it must be the only free Render service kept awake.
- GitHub can start scheduled runs late when it is busy, so an occasional cold start is
  still possible, and it pauses scheduled workflows in a repository with no commits for
  60 days (re-enable it in the Actions tab).
- Neon's free database still sleeps after 5 idle minutes (the ping doesn't touch it), which
  adds about a second to the first query after a pause.
- The alternative is a paid instance (about $7 a month for Render Starter): it never sleeps,
  so the workflow can then be deleted.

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
- [x] Radiant glassmorphism redesign with Recharts, later a warm charcoal/brown theme with a light mode
- [x] Multi-currency support (every ISO 4217 currency, historical exchange rates)
- [x] Game-style "results reveal" after importing a statement
- [x] statsmodels forecast with prediction
      intervals, IsolationForest anomalies, KMeans spending personas, analysis notebook
- [x] "Ask your data" assistant using LLM tool calling
- [x] Bank sync with Plaid (Sandbox)
- [x] Markets: indices, search, charts, watchlist and portfolio (Twelve Data)
- [x] Category prediction removed: you choose categories, in bulk when importing
