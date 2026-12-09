import asyncio
from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, Query, Response, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select, union
from sqlalchemy.orm import Session

from app import market_data, market_stream, portfolio, schemas
from app.config import CORS_ORIGINS
from app.database import get_db
from app.dependencies import get_current_user, user_from_token
from app.models import Trade, User, WatchlistItem

router = APIRouter(prefix="/market", tags=["Markets"])


def _fail(error: market_data.MarketError) -> HTTPException:
    if isinstance(error, market_data.SymbolNotFound):
        return HTTPException(status.HTTP_404_NOT_FOUND, str(error))
    return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error))


@router.get("/status", response_model=schemas.MarketStatus)
def market_status(_: User = Depends(get_current_user)):
    """Whether market data is on, and whether US prices are streaming live right now."""
    provider = market_data.get_provider()
    stream = market_stream.stream
    return {
        "enabled": provider is not None,
        "provider": provider.name if provider else None,
        "live": stream is not None and stream.connected,
        "live_provider": stream.name if stream is not None else None,
        "us_market_open": market_stream.us_market_open(),
        "charts": market_data.has_charts(provider),
    }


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
        item = portfolio.add_to_watchlist(db, current_user, data.symbol, data.name)
    except portfolio.TradeRejected as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from None
    market_stream.symbols_changed()
    return item


@router.delete("/watchlist/{symbol}", status_code=status.HTTP_204_NO_CONTENT)
def remove_from_watchlist(
    symbol: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
):
    if not portfolio.remove_from_watchlist(db, current_user, symbol.strip().upper()):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not on your watchlist.")
    market_stream.symbols_changed()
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
        trade = portfolio.add_trade(db, current_user, data)
    except portfolio.TradeRejected as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
    market_stream.symbols_changed()
    return trade


@router.delete("/trades/{trade_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_trade(trade_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    try:
        deleted = portfolio.delete_trade(db, current_user, trade_id)
    except portfolio.TradeRejected as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None
    if not deleted:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Trade not found.")
    market_stream.symbols_changed()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/portfolio", response_model=schemas.Portfolio)
def get_portfolio(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Holdings, value and profit/loss; totals in your base currency."""
    return portfolio.summary(db, current_user)


# ---------- Live prices ----------
# Browser protocol (JSON messages):
#   client -> {"type": "auth", "token": "<JWT>"}            first message, within 10 s
#   server -> {"type": "ready", "status": {...}}
#   client -> {"type": "subscribe", "symbols": ["AAPL", ...]}  any time; replaces the list
#   server -> {"type": "subscribed", "symbols": [...], "rejected": [...]}
#   server -> {"type": "tick", "symbol", "price", "change", "change_percent", "time"}
#   server -> {"type": "status", "status": {"live", "market_open", "provider"}}  on change and every 25 s
# Only US symbols in the user's own watchlist or portfolio are streamed, at most one tick
# per symbol per second. Close codes: 4401 not signed in, 1008 origin not allowed.

AUTH_TIMEOUT = 10
KEEPALIVE = 25
NOT_SIGNED_IN = 4401


@contextmanager
def _session(websocket: WebSocket):
    """A short database session (honours the test override of get_db)."""
    factory = websocket.app.dependency_overrides.get(get_db, get_db)
    sessions = factory()
    db = next(sessions)
    try:
        yield db
    finally:
        sessions.close()


def _authenticate(websocket: WebSocket, token: str | None) -> int | None:
    with _session(websocket) as db:
        user = user_from_token(db, token)
        return user.id if user else None


def _allowed_symbols(websocket: WebSocket, user_id: int) -> set[str]:
    """US symbols in the user's watchlist or trades."""
    with _session(websocket) as db:
        symbols = db.scalars(union(
            select(WatchlistItem.symbol).where(WatchlistItem.user_id == user_id),
            select(Trade.symbol).where(Trade.user_id == user_id),
        )).all()
    return {s for s in symbols if market_stream.is_us_symbol(s)}


def _status() -> dict:
    stream = market_stream.stream
    if stream is None:
        return {"live": False, "market_open": market_stream.us_market_open(), "provider": None}
    return stream.status()


@router.websocket("/live")
async def live_prices(websocket: WebSocket):
    """Real-time prices for US stocks in your watchlist and portfolio (see the protocol above)."""
    origin = websocket.headers.get("origin")
    if origin is not None and origin not in CORS_ORIGINS:
        await websocket.close(code=1008)
        return
    await websocket.accept()

    try:
        first = await asyncio.wait_for(websocket.receive_json(), AUTH_TIMEOUT)
    except (TimeoutError, ValueError, WebSocketDisconnect):
        first = None
    token = first.get("token") if isinstance(first, dict) and first.get("type") == "auth" else None
    user_id = await asyncio.to_thread(_authenticate, websocket, token) if isinstance(token, str) else None
    if user_id is None:
        await websocket.send_json({"type": "error", "detail": "Not signed in"})
        await websocket.close(code=NOT_SIGNED_IN)
        return

    await websocket.send_json({"type": "ready", "status": _status()})
    stream = market_stream.stream
    listener = stream.listen(set()) if stream is not None else None
    throttle = market_stream.Throttle(1.0)
    loop = asyncio.get_running_loop()
    last_sent = loop.time()

    async def send(message: dict) -> None:
        nonlocal last_sent
        await websocket.send_json(message)
        last_sent = loop.time()

    sent_time: dict[str, str] = {}

    async def send_tick(symbol: str) -> None:
        message = stream.tick_message(symbol) if stream is not None else None
        if message is not None and sent_time.get(symbol) != message["time"]:  # skip repeats
            sent_time[symbol] = message["time"]
            await send(message)

    async def receive() -> None:
        while True:
            message = await websocket.receive_json()
            if not isinstance(message, dict) or message.get("type") != "subscribe":
                continue
            asked = message.get("symbols")
            asked = {str(s).strip().upper() for s in asked} if isinstance(asked, list) else set()
            allowed = await asyncio.to_thread(_allowed_symbols, websocket, user_id)
            granted = sorted(asked & allowed)[:market_stream.MAX_SYMBOLS]
            if listener is not None:
                listener.symbols = set(granted)
            await send({"type": "subscribed", "symbols": granted, "rejected": sorted(asked - set(granted))})
            for symbol in granted:  # what we already know, straight away
                if stream is not None and symbol in stream.latest and throttle.offer(symbol):
                    await send_tick(symbol)

    async def push() -> None:
        while True:
            held = throttle.wait()
            timeout = held if held is not None else KEEPALIVE
            event = None
            if listener is not None:
                try:
                    event = await asyncio.wait_for(listener.queue.get(), timeout)
                except TimeoutError:
                    pass
            else:
                await asyncio.sleep(timeout)
            if event is not None:
                kind, symbol = event
                if kind == "status":
                    await send({"type": "status", "status": _status()})
                elif symbol in (listener.symbols if listener else ()) and throttle.offer(symbol):
                    await send_tick(symbol)
            for symbol in throttle.due():
                await send_tick(symbol)
            if loop.time() - last_sent >= KEEPALIVE:
                await send({"type": "status", "status": _status()})

    tasks = {asyncio.create_task(receive()), asyncio.create_task(push())}
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
        if listener is not None:
            stream.unlisten(listener)
