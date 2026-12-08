from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import crud, exchange, ml, schemas
from app.analytics import anomalies as anomaly_model
from app.analytics import forecasting, personas
from app.database import get_db
from app.dependencies import get_current_user
from app.models import Expense, User

router = APIRouter(prefix="/ml", tags=["Machine learning"])


@router.get("/forecast", response_model=schemas.Forecast)
def forecast(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Next month's spending with 80% / 95% intervals, from the model that backtests best."""
    return forecasting.forecast(crud.get_monthly_totals(db, current_user.id), date.today())


@router.get("/anomalies", response_model=list[schemas.Anomaly])
def anomalies(
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Unusually large expenses (IsolationForest), each with the reasons it stands out."""
    expenses = {
        e.id: e
        for e in db.scalars(
            select(Expense)
            .options(selectinload(Expense.category))
            .where(Expense.user_id == current_user.id)
        )
    }
    found = anomaly_model.find(
        [
            anomaly_model.Item(
                e.id, e.category.name, e.amount, e.note, e.currency, current_user.base_currency
            )
            for e in expenses.values()
        ]
    )
    return [
        {
            "expense": expenses[a.expense_id],
            "typical": a.typical,
            "ratio": a.ratio,
            "score": a.score,
            "reason": a.reason,
            "reasons": a.reasons,
            "method": a.method,
        }
        for a in found[:limit]
    ]


@router.get("/persona", response_model=schemas.Persona)
def persona(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Which spending persona you are closest to, learned with KMeans from synthetic people."""
    today = date.today()
    try:
        to_gbp = exchange.get_rate(db, current_user.base_currency, "GBP", today)
        db.commit()  # keep any exchange rates that were downloaded
    except exchange.RateUnavailableError:
        # Only the size of monthly spending needs GBP; an approximate rate is enough.
        to_gbp = Decimal(1) / Decimal(str(personas.reference_rate(current_user.base_currency)))
    spends = [
        personas.Spend(e.expense_date, e.category.name, float(e.amount * to_gbp),
                       e.currency != current_user.base_currency)
        for e in db.scalars(
            select(Expense)
            .options(selectinload(Expense.category))
            .where(Expense.user_id == current_user.id, Expense.expense_date <= today)
        )
    ]
    return personas.persona(spends)


@router.get("/savings", response_model=schemas.SavingsPlan)
def savings(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """How much you can save next month (income minus forecast spending), and where to cut back."""
    today = date.today()
    forecast_result = forecasting.forecast(crud.get_monthly_totals(db, current_user.id), today)
    return ml.savings_plan(
        crud.get_category_month_totals(db, current_user.id),
        forecast_result,
        current_user.monthly_income,
        today,
        current_user.base_currency,
    )
