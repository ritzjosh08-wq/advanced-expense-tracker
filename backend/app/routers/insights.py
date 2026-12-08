from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import crud, ml, schemas
from app.database import get_db
from app.dependencies import get_current_user
from app.models import Expense, User

router = APIRouter(prefix="/ml", tags=["Machine learning"])


@router.get("/categorise", response_model=schemas.CategoryPrediction)
def categorise(
    note: str = Query(min_length=1, max_length=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Predict the category for an expense note, e.g. "Tesco" -> Food."""
    model = crud.train_classifier(db, current_user.id)
    ranked = model.predict_proba(note)
    best, confidence = ranked[0] if ranked else (None, 0.0)
    return {
        "category": best,
        "confidence": round(confidence, 3),
        "alternatives": [
            {"category": c, "confidence": round(p, 3)} for c, p in ranked[1:4] if p >= 0.05
        ],
    }


@router.get("/forecast", response_model=schemas.Forecast)
def forecast(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Predict next month's total spending from the trend of recent full months."""
    return ml.forecast_next_month(crud.get_monthly_totals(db, current_user.id), date.today())


@router.get("/anomalies", response_model=list[schemas.Anomaly])
def anomalies(
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Expenses that are unusually large compared with the rest of their category."""
    expenses = {
        e.id: e
        for e in db.scalars(
            select(Expense)
            .options(selectinload(Expense.category))
            .where(Expense.user_id == current_user.id)
        )
    }
    found = ml.find_anomalies([(e.id, e.category.name, e.amount) for e in expenses.values()])
    return [
        {
            "expense": expenses[a.expense_id],
            "typical": a.typical,
            "ratio": a.ratio,
            "score": a.score,
            "reason": a.reason,
        }
        for a in found[:limit]
    ]


@router.get("/savings", response_model=schemas.SavingsPlan)
def savings(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """How much you can save next month (income minus forecast spending), and where to cut back."""
    today = date.today()
    forecast_result = ml.forecast_next_month(crud.get_monthly_totals(db, current_user.id), today)
    return ml.savings_plan(
        crud.get_category_month_totals(db, current_user.id),
        forecast_result,
        current_user.monthly_income,
        today,
        current_user.base_currency,
    )
