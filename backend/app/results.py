"""The numbers behind the dashboard, each cached per user (see app.cache).

Both the single-purpose endpoints (/stats/*, /ml/*, /budgets/status, /expenses) and the
combined GET /dashboard use these functions, so they share one cache. Results are plain
data (dicts and lists), never database objects, so they can outlive the request.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import crud, exchange, ml, schemas
from app.analytics import anomalies as anomaly_model
from app.analytics import forecasting, personas
from app.cache import results
from app.models import Expense, User

ANOMALY_LIMIT = 100  # the most any request may ask for; smaller limits slice this list


def _key(filters: dict) -> tuple:
    return tuple(sorted((k, v) for k, v in filters.items() if v))


def expenses(db: Session, user: User, **filters) -> list[dict]:
    return results.get(user, "expenses", _key(filters), lambda: [
        schemas.ExpenseOut.model_validate(e).model_dump()
        for e in crud.list_expenses(db, user.id, **filters)
    ])


def summary(db: Session, user: User, **filters) -> dict:
    return results.get(user, "summary", _key(filters), lambda: crud.get_summary(db, user.id, **filters))


def by_category(db: Session, user: User, **filters) -> list[dict]:
    return results.get(user, "by_category", _key(filters),
                       lambda: crud.get_totals_by_category(db, user.id, **filters))


def monthly(db: Session, user: User, **filters) -> list[dict]:
    return results.get(user, "monthly", _key(filters),
                       lambda: crud.get_monthly_totals(db, user.id, **filters))


def budget_report(db: Session, user: User, month: str) -> dict:
    return results.get(user, "budgets", month, lambda: crud.get_budget_report(db, user.id, month))


def forecast(db: Session, user: User) -> dict:
    return results.get(user, "forecast", None,
                       lambda: forecasting.forecast(monthly(db, user), date.today()))


def savings(db: Session, user: User) -> dict:
    return results.get(user, "savings", None, lambda: ml.savings_plan(
        crud.get_category_month_totals(db, user.id),
        forecast(db, user),
        user.monthly_income,
        date.today(),
        user.base_currency,
    ))


def anomalies(db: Session, user: User, limit: int) -> list[dict]:
    """Unusually large expenses (IsolationForest). Fitting the model is the slowest thing
    the API does, so the full list is cached and each request takes what it needs."""

    def compute() -> list[dict]:
        rows = {
            e.id: e
            for e in db.scalars(
                select(Expense).options(selectinload(Expense.category)).where(Expense.user_id == user.id)
            )
        }
        found = anomaly_model.find([
            anomaly_model.Item(e.id, e.category.name, e.amount, e.note, e.currency, user.base_currency)
            for e in rows.values()
        ])
        return [
            schemas.Anomaly(
                expense=schemas.ExpenseOut.model_validate(rows[a.expense_id]),
                typical=a.typical, ratio=a.ratio, score=a.score, reason=a.reason,
                reasons=a.reasons, method=a.method,
            ).model_dump()
            for a in found[:ANOMALY_LIMIT]
        ]

    return results.get(user, "anomalies", None, compute)[:limit]


def persona(db: Session, user: User) -> dict:
    def compute() -> dict:
        today = date.today()
        try:
            to_gbp = exchange.get_rate(db, user.base_currency, "GBP", today)
            db.commit()  # keep any exchange rates that were downloaded
        except exchange.RateUnavailableError:
            # Only the size of monthly spending needs GBP; an approximate rate is enough.
            to_gbp = Decimal(1) / Decimal(str(personas.reference_rate(user.base_currency)))
        spends = [
            personas.Spend(e.expense_date, e.category.name, float(e.amount * to_gbp),
                           e.currency != user.base_currency)
            for e in db.scalars(
                select(Expense)
                .options(selectinload(Expense.category))
                .where(Expense.user_id == user.id, Expense.expense_date <= today)
            )
        ]
        return personas.persona(spends)

    return results.get(user, "persona", None, compute)
