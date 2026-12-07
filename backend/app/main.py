from fastapi import Depends, FastAPI, HTTPException, status
from datetime import date
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db

app = FastAPI(
    title ="Advanced Expense Tracker API",
    version="0.1.0",
)


@app.get("/")
def health_check():
    return {"status": "ok"}

@app.get("/categories", response_model=list[schemas.CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return crud.list_categories(db)

@app.get("/expenses", response_model=list[schemas.ExpenseOut])
def list_expenses(
    db: Session = Depends(get_db),
    category: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
):
    return crud.list_expenses(db, category=category, start_date=start_date, end_date=end_date)

@app.get("/expenses/{expense_id}",response_model=schemas.ExpenseOut)
def get_expense(expense_id: int, db: Session = Depends(get_db)):
    expense = crud.get_expense(db, expense_id)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    return expense

@app.post("/expenses", response_model=schemas.ExpenseOut, status_code=status.HTTP_201_CREATED)
def create_expenses(data: schemas.ExpenseCreate, db: Session = Depends(get_db)):
    return crud.create_expense(db, data)

@app.delete("/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expenses(expense_id: int, db: Session = Depends(get_db)):
    deleted = crud.delete_expense(db, expense_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    return None

@app.patch("/expenses/{expense_id}",response_model=schemas.ExpenseOut)
def update_expense(expense_id: int,data: schemas.ExpenseUpdate, db: Session = Depends(get_db)):
    expense = crud.update_expense(db, expense_id, data)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    return expense

@app.get("/stats/summary", response_model=schemas.SummaryOut)
def stats_summary(db: Session = Depends(get_db)):
    return crud.get_summary(db)

@app.get("/stats/by-category", response_model=list[schemas.CategoryTotal])
def stats_by_category(db: Session = Depends(get_db)):
    return crud.get_totals_by_category(db)

@app.get("/stats/monthly", response_model=list[schemas.MonthlyTotal])
def stats_monthly(db: Session = Depends(get_db)):
    return crud.get_monthly_totals(db)


