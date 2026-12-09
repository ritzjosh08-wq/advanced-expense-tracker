from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import results, schemas
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User

router = APIRouter(prefix="/ml", tags=["Machine learning"])


@router.get("/forecast", response_model=schemas.Forecast)
def forecast(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Next month's spending with 80% / 95% intervals, from the model that backtests best."""
    return results.forecast(db, current_user)


@router.get("/anomalies", response_model=list[schemas.Anomaly])
def anomalies(
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Unusually large expenses (IsolationForest), each with the reasons it stands out."""
    return results.anomalies(db, current_user, limit)


@router.get("/persona", response_model=schemas.Persona)
def persona(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Which spending persona you are closest to, learned with KMeans from synthetic people."""
    return results.persona(db, current_user)


@router.get("/savings", response_model=schemas.SavingsPlan)
def savings(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """How much you can save next month (income minus forecast spending), and where to cut back."""
    return results.savings(db, current_user)
