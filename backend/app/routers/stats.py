from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("/summary", response_model=schemas.SummaryOut)
def summary(db: Session = Depends(get_db)):
    return crud.get_summary(db)


@router.get("/by-category", response_model=list[schemas.CategoryTotal])
def by_category(db: Session = Depends(get_db)):
    return crud.get_totals_by_category(db)


@router.get("/monthly", response_model=list[schemas.MonthlyTotal])
def monthly(db: Session = Depends(get_db)):
    return crud.get_monthly_totals(db)



