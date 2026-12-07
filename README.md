# Advanced Expense Tracker

A full-stack expense tracker: a **FastAPI + PostgreSQL** REST API with JWT auth, a
**React + Vite + Tailwind** dashboard, and the original command-line version.

## Features

- Register / log in with email and password (Argon2 hashing, JWT bearer tokens)
- Every user sees only their own expenses
- Add, edit and delete expenses; categories are created on the fly
- Filter by category and date range
- Summary cards, spending-by-category and monthly-spending charts that follow the filters
- Export the (filtered) expenses as CSV
- 50-odd API tests with pytest

## Project layout

```
backend/    FastAPI app (app/) and pytest suite (tests/)
frontend/   React single-page app
database/   schema.sql and seed.sql for PostgreSQL
cli/        Original JSON-file command-line tracker
```

## Getting started

### 1. Database

Requires PostgreSQL 14+.

```bash
createdb expense_tracker
createdb expense_tracker_test
psql expense_tracker -f database/schema.sql
psql expense_tracker -f database/seed.sql
```

### 2. Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then edit DATABASE_URL, TEST_DATABASE_URL and SECRET_KEY
fastapi dev app/main.py
```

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
| `VITE_API_URL` | frontend | Base URL of the API (default `http://localhost:8000`) |

## API

All endpoints except `/`, `/auth/register`, `/auth/login` and `/categories` need an
`Authorization: Bearer <token>` header.

| Method | Path | Description |
|---|---|---|
| GET | `/` | Health check |
| POST | `/auth/register` | Create an account (`{email, password}`) |
| POST | `/auth/login` | Form fields `username`, `password` → `{access_token}` |
| GET | `/auth/me` | Current user |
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

`/expenses`, `/expenses/export` and every `/stats/*` endpoint accept the same optional
query filters: `category`, `start_date`, `end_date` (ISO dates, inclusive).
