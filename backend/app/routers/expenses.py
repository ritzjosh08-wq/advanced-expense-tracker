from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db
from app.dependencies import expense_filters, get_current_user
from app.models import User

router = APIRouter(prefix="/expenses", tags=["Expenses"])


@router.get("", response_model=list[schemas.ExpenseOut])
def list_expenses(
    filters: dict = Depends(expense_filters),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return crud.list_expenses(db, current_user.id, **filters)


@router.get("/export", response_class=Response)
def export_expenses(
    filters: dict = Depends(expense_filters),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Download the (optionally filtered) expenses as a CSV file."""
    csv_text = crud.export_expenses_csv(db, current_user.id, **filters)
    filename = f"expenses-{date.today().isoformat()}.csv"
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{expense_id}", response_model=schemas.ExpenseOut)
def get_expense(
    expense_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    expense = crud.get_expense(db, current_user.id, expense_id)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    return expense


@router.post("", response_model=schemas.ExpenseOut, status_code=status.HTTP_201_CREATED)
def create_expense(
    data: schemas.ExpenseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return crud.create_expense(db, current_user.id, data)


@router.patch("/{expense_id}", response_model=schemas.ExpenseOut)
def update_expense(
    expense_id: int,
    data: schemas.ExpenseUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    expense = crud.update_expense(db, current_user.id, expense_id, data)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    return expense


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(
    expense_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not crud.delete_expense(db, current_user.id, expense_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
