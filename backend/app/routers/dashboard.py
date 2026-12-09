from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import crud, results, schemas
from app.database import get_db
from app.dependencies import expense_filters, get_current_user
from app.models import User

router = APIRouter(tags=["Dashboard"])


@router.get("/dashboard", response_model=schemas.Dashboard)
def dashboard(
    filters: dict = Depends(expense_filters),
    month: str | None = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Everything the dashboard shows first, in one request.

    The filters (category, start_date, end_date) apply to the expense list and the stats;
    `month` picks the budget month (default: this month). Budget alerts always use this
    month. The slower model results (anomalies, persona) and market data load separately.
    """
    this_month = date.today().strftime("%Y-%m")
    budget_month = month or this_month
    budget_report = results.budget_report(db, current_user, budget_month)
    return {
        "expenses": results.expenses(db, current_user, **filters),
        "summary": results.summary(db, current_user, **filters),
        "by_category": results.by_category(db, current_user, **filters),
        "all_time_by_category": results.by_category(db, current_user),
        "monthly": results.monthly(db, current_user, **filters),
        "categories": crud.list_categories(db),
        "budget_report": budget_report,
        "alerts_report": budget_report if budget_month == this_month
        else results.budget_report(db, current_user, this_month),
        "forecast": results.forecast(db, current_user),
        "savings": results.savings(db, current_user),
    }
