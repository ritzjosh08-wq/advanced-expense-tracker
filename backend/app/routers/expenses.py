from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db

router = APIRouter(prefix="/expenses", tags=["Expenses"])


@router.get("", response_model=list[schemas.ExpenseOut])
def list_expenses(
    category: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
):
    return crud.list_expenses(db, category=category, start_date=start_date, end_date=end_date)

@router.get("/{expense_id}", response_model=schemas.ExpenseOut)
def get_expense(expense_id: int,db: Session = Depends(get_db)):
    expense = crud.get_expense(db, expense_id)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND , detail="Expense not found")
    return expense

@router.post("", response_model=schemas.ExpenseOut, status_code=status.HTTP_201_CREATED)
def create_expense(data: schemas.ExpenseCreate, db: Session = Depends(get_db)):
    return crud.create_expense(db, data)

@router.patch("/{expense_id}", response_model=schemas.ExpenseOut)
def update_expense(expense_id: int,data: schemas.ExpenseUpdate, db: Session = Depends(get_db)):
    expense = crud.update_expense(db, expense_id,data)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    return expense

@router.delete("/{expense_id}", status_code= status.HTTP_204_NO_CONTENT)
def delete_expense(expense_id: int,db: Session = Depends(get_db)):
    if not crud.delete_expense(db, expense_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
