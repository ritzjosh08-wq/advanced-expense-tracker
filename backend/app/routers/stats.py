from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User

router = APIRouter(prefix="/stats", tags=["Stats"])


@router.get("/summary", response_model=schemas.SummaryOut)
def summary(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return crud.get_summary(db, current_user.id)


@router.get("/by-category", response_model=list[schemas.CategoryTotal])
def by_category(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return crud.get_totals_by_category(db, current_user.id)


@router.get("/monthly", response_model=list[schemas.MonthlyTotal])
def monthly(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return crud.get_monthly_totals(db, current_user.id)