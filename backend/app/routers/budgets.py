from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app import crud, results, schemas
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User

router = APIRouter(prefix="/budgets", tags=["Budgets"])


@router.get("", response_model=list[schemas.BudgetOut])
def list_budgets(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return crud.list_budgets(db, current_user.id)


@router.put("", response_model=schemas.BudgetOut)
def set_budget(
    data: schemas.BudgetIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create or update the monthly limit for a category."""
    return crud.set_budget(db, current_user, data)


@router.delete("/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_budget(
    budget_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not crud.delete_budget(db, current_user.id, budget_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Budget not found")


@router.get("/status", response_model=schemas.BudgetReport)
def budget_status(
    month: str | None = Query(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Spending against each budget for a month (YYYY-MM, default: this month)."""
    return results.budget_report(db, current_user, month or date.today().strftime("%Y-%m"))
