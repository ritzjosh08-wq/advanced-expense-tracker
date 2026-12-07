from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db
from app.dependencies import expense_filters, get_current_user
from app.models import User

router = APIRouter(prefix="/stats", tags=["Stats"])

# Every stats endpoint accepts the same optional filters as GET /expenses
# (category, start_date, end_date), so the numbers match the filtered list.


@router.get("/summary", response_model=schemas.SummaryOut)
def summary(
    filters: dict = Depends(expense_filters),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return crud.get_summary(db, current_user.id, **filters)


@router.get("/by-category", response_model=list[schemas.CategoryTotal])
def by_category(
    filters: dict = Depends(expense_filters),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return crud.get_totals_by_category(db, current_user.id, **filters)


@router.get("/monthly", response_model=list[schemas.MonthlyTotal])
def monthly(
    filters: dict = Depends(expense_filters),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return crud.get_monthly_totals(db, current_user.id, **filters)
