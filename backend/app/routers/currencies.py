from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app import exchange, schemas
from app.currencies import CURRENCIES
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User

router = APIRouter(prefix="/currencies", tags=["Currencies"])


@router.get("", response_model=list[schemas.CurrencyOut])
def list_currencies():
    """Every supported ISO 4217 currency with its number of decimal places."""
    return [
        {"code": code, "name": name, "decimals": places}
        for code, (name, places) in sorted(CURRENCIES.items())
    ]


@router.get("/rate", response_model=schemas.RateOut)
def get_rate(
    source: schemas.CurrencyCode = Query(description="Currency converted from, e.g. EUR"),
    target: schemas.CurrencyCode | None = Query(
        default=None, description="Currency converted to; default: your base currency"
    ),
    on: date | None = Query(default=None, description="Day of the rate; default: today"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """How many units of `target` one unit of `source` bought on a day (cached)."""
    target = target or current_user.base_currency
    day = on or date.today()
    rate = exchange.get_rate(db, source, target, day)
    db.commit()  # keep any newly downloaded rates
    return {"source": source, "target": target, "date": day, "rate": rate}
