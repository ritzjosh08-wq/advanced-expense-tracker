from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app import market_data, portfolio, schemas
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User

router = APIRouter(prefix="/market", tags=["Markets"])


def _fail(error: market_data.MarketError) -> HTTPException:
    if isinstance(error, market_data.SymbolNotFound):
        return HTTPException(status.HTTP_404_NOT_FOUND, str(error))
    return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))


@router.get("/status", response_model=schemas.MarketStatus)
def market_status(_: User = Depends(get_current_user)):
    provider = market_data.get_provider()
    return {"enabled": provider is not None, "provider": provider.name if provider else None}


@router.get("/indices", response_model=list[schemas.MarketIndex])
def indices(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    """Major indices, each through a US-listed ETF that tracks it."""
    try:
        return market_data.indices(db)
    except market_data.MarketError as error:
        raise _fail(error) from None


@router.get("/search", response_model=list[schemas.SymbolMatch])
def search(
    q: str = Query(min_length=1, max_length=50),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    try:
        return market_data.search(db, q)
    except market_data.MarketError as error:
        raise _fail(error) from None


@router.get("/quote/{symbol}", response_model=schemas.Quote)
def quote(symbol: str, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    try:
        return market_data.quote(db, symbol)
    except market_data.MarketError as error:
        raise _fail(error) from None


@router.get("/history/{symbol}", response_model=schemas.PriceHistory)
def history(
    symbol: str,
    range_: schemas.MarketRange = Query("1M", alias="range"),
    background: bool = Query(False, description="A sparkline: may wait while requests are scarce"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    try:
        return market_data.history(db, symbol, range_, background)
    except market_data.MarketError as error:
        raise _fail(error) from None


# ---------- Watchlist ----------


@router.get("/watchlist", response_model=list[schemas.WatchlistOut])
def get_watchlist(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Your watchlist with the latest quotes (cached; missing if none could be fetched)."""
    items = portfolio.watchlist(db, current_user)
    found = market_data.quotes(db, [i.symbol for i in items]) if items and market_data.enabled() else {}
    return [{**schemas.WatchlistOut.model_validate(i).model_dump(exclude={"quote"}), "quote": found.get(i.symbol)}
            for i in items]


@router.post("/watchlist", response_model=schemas.WatchlistOut, status_code=status.HTTP_201_CREATED)
def add_to_watchlist(
    data: schemas.WatchlistIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return portfolio.add_to_watchlist(db, current_user, data.symbol, data.name)
    except portfolio.TradeRejected as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None


@router.delete("/watchlist/{symbol}", status_code=status.HTTP_204_NO_CONTENT)
def remove_from_watchlist(
    symbol: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    if not portfolio.remove_from_watchlist(db, current_user, symbol.strip().upper()):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not on your watchlist.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- Portfolio ----------


@router.get("/trades", response_model=list[schemas.TradeOut])
def list_trades(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return list(reversed(portfolio.trades(db, current_user)))


@router.post("/trades", response_model=schemas.TradeOut, status_code=status.HTTP_201_CREATED)
def add_trade(
    data: schemas.TradeIn, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    try:
        return portfolio.add_trade(db, current_user, data)
    except portfolio.TradeRejected as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None


@router.delete("/trades/{trade_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_trade(trade_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    try:
        deleted = portfolio.delete_trade(db, current_user, trade_id)
    except portfolio.TradeRejected as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
    if not deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Trade not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/portfolio", response_model=schemas.Portfolio)
def get_portfolio(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Holdings, value and profit/loss; totals in your base currency."""
    return portfolio.summary(db, current_user)
