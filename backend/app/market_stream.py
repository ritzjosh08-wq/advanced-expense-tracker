"""Real-time US stock prices from Finnhub's WebSocket, shared by every user.

One upstream connection (FINNHUB_API_KEY; the feature is off without it) subscribes to the
US symbols in everyone's watchlists and portfolios: at most 50, the most used first. The
latest trade price per symbol is kept in memory, pushed to browsers through /market/live
(at most one update per symbol per second for each browser), and written to the market
cache every 30 seconds so the REST quotes stay fresh too.

If Finnhub is down or rejects the key, nothing breaks: browsers are told prices are
delayed and keep using the cached REST quotes (Twelve Data), and the connection is retried
with exponential backoff. The key is only ever sent to Finnhub, never to a browser.
"""

import asyncio
import json
import logging
import os
import random
import re
import threading
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from datetime import time as clock_time
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from sqlalchemy import select, union
from sqlalchemy.orm import Session

from app.models import MarketCache, Trade, WatchlistItem

log = logging.getLogger(__name__)

URL = "wss://ws.finnhub.io"
REST_URL = "https://finnhub.io/api/v1"
MAX_SYMBOLS = 50  # Finnhub's free plan
CACHE_EVERY = 30  # seconds between writes of the latest prices to market_cache
MAX_BACKOFF = 60  # seconds
STABLE_AFTER = 60  # a connection that lasted this long resets the backoff
# US tickers only (AAPL, BRK.B); "VOD:LSE" and other exchanges stay on delayed quotes.
US_SYMBOL = re.compile(r"^[A-Z][A-Z.\-]{0,9}$")

# ---------- US market hours ----------

NEW_YORK = ZoneInfo("America/New_York")
OPEN, CLOSE = clock_time(9, 30), clock_time(16, 0)
# NYSE / Nasdaq full-day holidays (early closes at 1pm are not modelled).
HOLIDAYS = {
    date(2026, 1, 1), date(2026, 1, 19), date(2026, 2, 16), date(2026, 4, 3), date(2026, 5, 25),
    date(2026, 6, 19), date(2026, 7, 3), date(2026, 9, 7), date(2026, 11, 26), date(2026, 12, 25),
    date(2027, 1, 1), date(2027, 1, 18), date(2027, 2, 15), date(2027, 3, 26), date(2027, 5, 31),
    date(2027, 6, 18), date(2027, 7, 5), date(2027, 9, 6), date(2027, 11, 25), date(2027, 12, 24),
}


def is_us_symbol(symbol: str) -> bool:
    return bool(US_SYMBOL.match(symbol))


def us_market_open(now: datetime | None = None) -> bool:
    """Whether the regular US session (9:30-16:00 New York time) is open."""
    local = (now or datetime.now(UTC)).astimezone(NEW_YORK)
    return local.weekday() < 5 and local.date() not in HOLIDAYS and OPEN <= local.time() < CLOSE


# ---------- Ticks and throttling ----------


@dataclass(frozen=True)
class Tick:
    symbol: str
    price: Decimal
    time: float  # Unix seconds of the trade


class Throttle:
    """At most one message per symbol per `interval` seconds; the newest value wins."""

    def __init__(self, interval: float = 1.0, clock: Callable[[], float] = time.monotonic):
        self.interval = interval
        self.clock = clock
        self.last: dict[str, float] = {}
        self.pending: set[str] = set()

    def offer(self, symbol: str) -> bool:
        """True if the symbol may be sent now; otherwise it is held until due."""
        now = self.clock()
        if now - self.last.get(symbol, float("-inf")) >= self.interval:
            self.last[symbol] = now
            self.pending.discard(symbol)
            return True
        self.pending.add(symbol)
        return False

    def due(self) -> list[str]:
        """Held symbols whose wait is over (marked as sent)."""
        now = self.clock()
        ready = sorted(s for s in self.pending if now - self.last[s] >= self.interval)
        for symbol in ready:
            self.last[symbol] = now
            self.pending.discard(symbol)
        return ready

    def wait(self) -> float | None:
        """Seconds until the next held symbol is due, or None if nothing is held."""
        if not self.pending:
            return None
        now = self.clock()
        return max(0.0, min(self.last[s] + self.interval - now for s in self.pending))


class Listener:
    """One browser connection: the symbols it follows and a queue of things to send it."""

    def __init__(self, symbols: set[str]):
        self.loop = asyncio.get_running_loop()
        self.symbols = set(symbols)
        self.queue: asyncio.Queue[tuple[str, str | None]] = asyncio.Queue()

    def notify(self, kind: str, symbol: str | None = None) -> None:
        # Thread-safe: ticks arrive on the stream's own event loop.
        self.loop.call_soon_threadsafe(self.queue.put_nowait, (kind, symbol))


# ---------- The stream ----------


def _default_connect(url: str):
    from websockets.asyncio.client import connect

    return connect(url, open_timeout=15, ping_interval=20, ping_timeout=20, max_queue=256)


def _fetch_quote(api_key: str, symbol: str) -> dict:
    """Finnhub's REST quote: {c: current, pc: previous close, t: Unix time, ...}."""
    import httpx

    response = httpx.get(f"{REST_URL}/quote", params={"symbol": symbol},
                         headers={"X-Finnhub-Token": api_key}, timeout=6)
    response.raise_for_status()
    return response.json()


def _session_key(now: datetime | None = None) -> tuple[date, bool]:
    """Changes at midnight New York time and at the open: when the previous close can change."""
    now = now or datetime.now(UTC)
    return now.astimezone(NEW_YORK).date(), us_market_open(now)


def _decimal(value) -> Decimal | None:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return result if result.is_finite() else None


class MarketStream:
    name = "Finnhub"

    def __init__(self, api_key: str, session_factory: Callable[[], Session] | None = None,
                 connect: Callable = _default_connect, sleep: Callable = asyncio.sleep, url: str = URL,
                 fetch_quote: Callable[[str, str], dict] = _fetch_quote, pace: float = 0.1):
        if session_factory is None:
            from app.database import SessionLocal

            session_factory = SessionLocal
        self._api_key = api_key
        self._session_factory = session_factory
        self._connect = connect
        self._sleep = sleep
        self._url = url
        self._fetch_quote = fetch_quote
        self._pace = pace  # seconds between REST calls (free plan: 30 a second, 60 a minute)
        self._close_session: dict[str, tuple] = {}  # when each previous close came from Finnhub
        self.latest: dict[str, Tick] = {}
        self.previous_close: dict[str, Decimal] = {}
        self.subscribed: set[str] = set()
        self.connected = False
        self._dirty: set[str] = set()  # symbols with prices not yet written to the cache
        self._listeners: set[Listener] = set()
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._changed: asyncio.Event | None = None

    # ----- what browsers see -----

    def status(self) -> dict:
        return {"live": self.connected, "market_open": us_market_open(), "provider": self.name}

    def listen(self, symbols: set[str]) -> Listener:
        listener = Listener(symbols)
        with self._lock:
            self._listeners.add(listener)
        return listener

    def unlisten(self, listener: Listener) -> None:
        with self._lock:
            self._listeners.discard(listener)

    def tick_message(self, symbol: str) -> dict | None:
        """{type: tick, symbol, price, change, change_percent, time} for the latest trade."""
        tick = self.latest.get(symbol)
        if tick is None:
            return None
        previous = self.previous_close.get(symbol)
        change = tick.price - previous if previous else None
        percent = (change / previous * 100).quantize(Decimal("0.01")) if previous else None
        return {
            "type": "tick",
            "symbol": symbol,
            "price": str(tick.price),
            "change": str(change) if change is not None else None,
            "change_percent": str(percent) if percent is not None else None,
            "time": datetime.fromtimestamp(tick.time, UTC).isoformat(),
        }

    def publish(self, tick: Tick) -> None:
        with self._lock:
            current = self.latest.get(tick.symbol)
            if current is not None and current.time > tick.time:
                return  # an older trade arriving late
            self.latest[tick.symbol] = tick
            self._dirty.add(tick.symbol)
            listeners = [lst for lst in self._listeners if tick.symbol in lst.symbols]
        for listener in listeners:
            listener.notify("tick", tick.symbol)

    def _set_connected(self, connected: bool) -> None:
        if connected == self.connected:
            return
        self.connected = connected
        with self._lock:
            listeners = list(self._listeners)
        for listener in listeners:
            listener.notify("status")

    def symbols_changed(self) -> None:
        """Call after a watchlist or trade change; the subscriptions follow (thread-safe)."""
        if self._loop is not None and self._changed is not None:
            self._loop.call_soon_threadsafe(self._changed.set)

    # ----- database -----

    def wanted_symbols(self) -> list[str]:
        """US symbols in any watchlist or portfolio, most users first, at most 50.
        Also loads each one's previous close from the cached quote, for the day's change."""
        with self._session_factory() as db:
            rows = db.execute(union(
                select(WatchlistItem.symbol, WatchlistItem.user_id),
                select(Trade.symbol, Trade.user_id),
            )).all()
            users = Counter(symbol for symbol, _ in rows if is_us_symbol(symbol))
            wanted = [s for s, _ in sorted(users.items(), key=lambda item: (-item[1], item[0]))][:MAX_SYMBOLS]
            for symbol in wanted:
                entry = db.get(MarketCache, f"quote:{symbol}")
                previous = _decimal((entry.payload or {}).get("previous_close")) if entry else None
                if previous and symbol not in self._close_session:  # Finnhub's own figure wins
                    self.previous_close[symbol] = previous
        return wanted

    def save_to_cache(self) -> int:
        """Write the newest prices into the cached REST quotes; returns how many."""
        with self._lock:
            dirty, self._dirty = self._dirty, set()
        if not dirty:
            return 0
        saved = 0
        is_open = us_market_open()
        with self._session_factory() as db:
            for symbol in sorted(dirty):
                entry = db.get(MarketCache, f"quote:{symbol}")
                message = self.tick_message(symbol)
                if entry is None or message is None:
                    continue  # the first REST fetch creates the full quote
                payload = dict(entry.payload)
                payload.update(price=message["price"], as_of=message["time"], is_market_open=is_open)
                if message["change"] is not None:
                    payload.update(change=message["change"], percent_change=message["change_percent"])
                entry.payload = payload
                entry.fetched_at = datetime.now(UTC)
                saved += 1
            db.commit()
        return saved

    # ----- the upstream connection -----

    def handle(self, raw: str | bytes) -> None:
        try:
            message = json.loads(raw)
        except ValueError:
            return
        kind = message.get("type")
        if kind == "trade":
            newest: dict[str, Tick] = {}
            for trade in message.get("data") or []:
                symbol, price = trade.get("s"), _decimal(trade.get("p"))
                if not symbol or price is None or price <= 0:
                    continue
                tick = Tick(symbol, price, (trade.get("t") or 0) / 1000)
                if symbol not in newest or tick.time >= newest[symbol].time:
                    newest[symbol] = tick
            for tick in newest.values():
                self.publish(tick)
        elif kind == "error":
            log.warning("Finnhub stream error: %s", message.get("msg"))

    def load_previous_closes(self, symbols) -> int:
        """Previous close (for the day's change) and the last price, from Finnhub's REST quote,
        for symbols not yet fetched this session. Returns how many were fetched."""
        session = _session_key()
        fetched = 0
        for symbol in sorted(symbols):
            if self._close_session.get(symbol) == session:
                continue
            if fetched:
                time.sleep(self._pace)
            try:
                data = self._fetch_quote(self._api_key, symbol) or {}
            except Exception as error:  # never log the error itself: its URL carries the key
                log.warning("Finnhub quote for %s failed (%s)", symbol, type(error).__name__)
                continue
            fetched += 1
            previous, price = _decimal(data.get("pc")), _decimal(data.get("c"))
            if not previous or previous <= 0:
                continue  # unknown symbol, or no data yet: try again next session
            self.previous_close[symbol] = previous
            self._close_session[symbol] = session
            if price and price > 0 and symbol not in self.latest:
                self.publish(Tick(symbol, price, float(data.get("t") or 0)))
        return fetched

    async def _sync(self, ws) -> None:
        wanted = set(await asyncio.to_thread(self.wanted_symbols))
        await asyncio.to_thread(self.load_previous_closes, wanted)
        for symbol in sorted(self.subscribed - wanted):
            await ws.send(json.dumps({"type": "unsubscribe", "symbol": symbol}))
        for symbol in sorted(wanted - self.subscribed):
            await ws.send(json.dumps({"type": "subscribe", "symbol": symbol}))
        self.subscribed = wanted

    async def _read(self, ws) -> None:
        async for raw in ws:
            self.handle(raw)
        raise ConnectionError("Finnhub closed the connection")

    async def _follow_changes(self, ws) -> None:
        while True:
            await self._changed.wait()
            self._changed.clear()
            await self._sync(ws)

    async def _save_regularly(self) -> None:
        while True:
            await asyncio.sleep(CACHE_EVERY)
            try:
                await asyncio.to_thread(self.load_previous_closes, set(self.subscribed))  # new day, or the open
                await asyncio.to_thread(self.save_to_cache)
            except Exception:
                log.exception("could not save live prices to the cache")

    async def connect_once(self) -> None:
        """One upstream session: subscribe, then read until it drops (raises when it does)."""
        async with self._connect(f"{self._url}?token={self._api_key}") as ws:
            self.subscribed = set()
            await self._sync(ws)
            self._set_connected(True)
            tasks = {asyncio.create_task(self._read(ws)), asyncio.create_task(self._follow_changes(ws))}
            try:
                done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    task.result()
            finally:
                for task in tasks:
                    task.cancel()
                self._set_connected(False)

    async def run(self, max_attempts: int | None = None) -> None:
        """Stay connected for good, reconnecting with exponential backoff (1 s up to 60 s)."""
        self._loop = asyncio.get_running_loop()
        self._changed = asyncio.Event()
        saver = asyncio.create_task(self._save_regularly())
        delay, attempts = 1.0, 0
        try:
            while max_attempts is None or attempts < max_attempts:
                attempts += 1
                started = time.monotonic()
                try:
                    await self.connect_once()
                except asyncio.CancelledError:
                    raise
                except Exception as error:  # never log the URL: it carries the key
                    response = getattr(error, "response", None)  # a refused handshake: 401, 429 ...
                    code = f" HTTP {response.status_code}" if getattr(response, "status_code", None) else ""
                    log.warning("Finnhub stream disconnected (%s%s); retrying in %.0f s",
                                type(error).__name__, code, delay)
                self._set_connected(False)
                if time.monotonic() - started >= STABLE_AFTER:
                    delay = 1.0
                await self._sleep(delay * (1 + random.random() * 0.2))
                delay = min(delay * 2, MAX_BACKOFF)
        finally:
            saver.cancel()
            self._set_connected(False)


# ---------- The one shared stream ----------

stream: MarketStream | None = None
_task: asyncio.Task | None = None


def start() -> None:
    """Start the stream if FINNHUB_API_KEY is set (called when the API starts)."""
    global stream, _task
    key = os.getenv("FINNHUB_API_KEY", "").strip()
    if not key or _task is not None:
        return
    # FINNHUB_WS_URL is only for local testing against a fake server.
    stream = MarketStream(key, url=os.getenv("FINNHUB_WS_URL") or URL)
    _task = asyncio.get_running_loop().create_task(stream.run())


async def stop() -> None:
    global stream, _task
    if _task is not None:
        _task.cancel()
        try:
            await _task
        except (asyncio.CancelledError, Exception):
            pass
    stream, _task = None, None


def symbols_changed() -> None:
    if stream is not None:
        stream.symbols_changed()
