"""Market data: quotes, price history and symbol search behind one swappable interface.

The provider is Twelve Data (free "Basic" plan: US stocks and ETFs, 8 requests a minute,
800 a day), switched on by TWELVE_DATA_API_KEY. Another provider only needs to implement
`MarketDataProvider` and be returned by `get_provider()`.

Every answer is cached in the `market_cache` table, and market data never holds up a page:
fresh cached data is returned as is; older cached data is returned at once, marked
`stale` with its "last updated" time, while a background thread refreshes it. Only data
never fetched before is fetched during the request (with a short timeout). All provider
calls stay within a per-minute and per-day request budget.

Free plans don't include stock indices, so each index is shown through a US-listed ETF
that tracks it (or the closest market ETF where none does); the ETF's symbol is returned
with it so the page can say so.
"""

import logging
import os
import re
import threading
import time
from collections import deque
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Protocol

import httpx
from sqlalchemy.orm import Session, sessionmaker

from app.models import MarketCache

SYMBOL_RE = re.compile(r"^[A-Z0-9][A-Z0-9.\-^]{0,19}(:[A-Z0-9]{1,15})?$")
RANGES = ("1D", "1W", "1M", "6M", "1Y", "5Y")

# (index name, ETF symbol, what the ETF tracks)
INDICES = [
    ("FTSE 100", "EWU", "MSCI United Kingdom"),
    ("S&P 500", "SPY", "S&P 500"),
    ("NASDAQ", "ONEQ", "Nasdaq Composite"),
    ("Dow Jones", "DIA", "Dow Jones Industrial Average"),
    ("NIFTY 50", "INDY", "NIFTY 50"),
    ("SENSEX", "INDA", "MSCI India"),
    ("Nikkei 225", "EWJ", "MSCI Japan"),
    ("DAX", "DAX", "DAX"),
]

# How long cached answers count as fresh, in seconds.
QUOTE_TTL = int(os.getenv("MARKET_QUOTE_TTL") or 300)
INDEX_TTL = 900  # the index strip is a glance; it needs 8 requests to refresh
# Requests per minute that background loads (indices, watchlist, portfolio, sparklines)
# leave free, so a chart or quote someone clicks on still loads.
RESERVED = int(os.getenv("MARKET_RESERVED_PER_MINUTE") or 3)
SEARCH_TTL = 24 * 3600
HISTORY_TTL = {"1D": 300, "1W": 1800, "1M": 6 * 3600, "6M": 6 * 3600, "1Y": 12 * 3600, "5Y": 24 * 3600}


class MarketError(Exception):
    """Market data can't be given; the message is shown to the person."""


class MarketDisabled(MarketError):
    pass


class SymbolNotFound(MarketError):
    pass


class ProviderError(Exception):
    """The provider failed or refused (rate limit, outage); cached data may still help."""


# ---------- Provider interface ----------


class MarketDataProvider(Protocol):
    name: str

    def quotes(self, symbols: list[str]) -> dict[str, dict | None]:
        """Quote per symbol (None if the symbol is unknown)."""

    def history(self, symbol: str, range_: str) -> list[dict]:
        """[{"time": ISO date or datetime, "close": str}], oldest first."""

    def search(self, query: str) -> list[dict]:
        """[{"symbol", "name", "exchange", "country", "currency", "type"}]."""


def _dec(value, divide: int = 1) -> str | None:
    """Provider numbers as exact decimal strings (None if missing)."""
    if value in (None, ""):
        return None
    try:
        return str(Decimal(str(value)) / divide)
    except InvalidOperation:
        return None


def _currency(code: str | None) -> tuple[str, int]:
    """(ISO code, divisor): London prices come in pence ("GBp"), shown here in pounds."""
    if code in ("GBp", "GBX"):
        return "GBP", 100
    return (code or "USD").upper(), 1


class TwelveData:
    """https://twelvedata.com/docs - quote, time_series and symbol_search."""

    name = "Twelve Data"
    BASE = "https://api.twelvedata.com"
    US_EXCHANGES = {"NASDAQ", "NYSE", "NYSE ARCA", "AMEX", "BATS", "CBOE", "OTC"}
    # range -> (interval, number of points)
    SERIES = {"1D": ("5min", 79), "1W": ("1h", 40), "1M": ("1day", 23),
              "6M": ("1day", 128), "1Y": ("1day", 253), "5Y": ("1week", 262)}

    def __init__(self, api_key: str):
        self.api_key = api_key

    def _get(self, path: str, params: dict) -> dict:
        try:
            with http_client() as client:
                response = client.get(f"{self.BASE}{path}", params={**params, "apikey": self.api_key})
            data = response.json()
        except (httpx.HTTPError, ValueError):
            raise ProviderError("unreachable") from None
        if response.status_code == 429 or (isinstance(data, dict) and data.get("code") == 429):
            raise ProviderError("rate limited")
        if response.status_code >= 500 or (isinstance(data, dict) and data.get("code") in (401, 403, 500)):
            raise ProviderError(str(data.get("message") if isinstance(data, dict) else response.status_code))
        return data

    @staticmethod
    def _error(item: dict) -> bool:
        return item.get("status") == "error" or "code" in item and "close" not in item

    def _quote(self, item: dict) -> dict:
        currency, d = _currency(item.get("currency"))
        return {
            "symbol": item.get("symbol"),
            "name": item.get("name"),
            "exchange": item.get("exchange"),
            "currency": currency,
            "price": _dec(item.get("close"), d),
            "change": _dec(item.get("change"), d),
            "percent_change": _dec(item.get("percent_change")),
            "open": _dec(item.get("open"), d),
            "high": _dec(item.get("high"), d),
            "low": _dec(item.get("low"), d),
            "previous_close": _dec(item.get("previous_close"), d),
            "volume": _dec(item.get("volume")),
            "market_cap": None,  # not part of the quote endpoint
            "is_market_open": bool(item.get("is_market_open")),
            "as_of": item.get("datetime"),
        }

    def quotes(self, symbols: list[str]) -> dict[str, dict | None]:
        data = self._get("/quote", {"symbol": ",".join(symbols)})
        if len(symbols) == 1:
            data = {symbols[0]: data}
        result: dict[str, dict | None] = {}
        for symbol in symbols:
            item = data.get(symbol)
            if not isinstance(item, dict) or self._error(item):
                if isinstance(item, dict) and item.get("code") == 429:
                    raise ProviderError("rate limited")
                result[symbol] = None
                continue
            quote = self._quote(item)
            quote["symbol"] = symbol  # keep our form ("VOD:LSE"), not the provider's
            result[symbol] = quote
        return result

    def history(self, symbol: str, range_: str) -> list[dict]:
        interval, points = self.SERIES[range_]
        data = self._get("/time_series", {"symbol": symbol, "interval": interval,
                                          "outputsize": points, "order": "asc"})
        if self._error(data):
            raise SymbolNotFound(f"No price history for {symbol}.")
        _, d = _currency((data.get("meta") or {}).get("currency"))
        return [{"time": v["datetime"], "close": _dec(v["close"], d)}
                for v in data.get("values", []) if _dec(v.get("close"))]

    def search(self, query: str) -> list[dict]:
        data = self._get("/symbol_search", {"symbol": query, "outputsize": 20})
        found = []
        for item in data.get("data", []):
            if item.get("instrument_type") not in {"Common Stock", "ETF", "Depositary Receipt"}:
                continue
            exchange = item.get("exchange") or ""
            symbol = item["symbol"] if exchange.upper() in self.US_EXCHANGES else f"{item['symbol']}:{exchange}"
            found.append({
                "symbol": symbol.upper(),
                "name": item.get("instrument_name"),
                "exchange": exchange,
                "country": item.get("country"),
                "currency": _currency(item["currency"])[0] if item.get("currency") else None,
                "type": item.get("instrument_type"),
            })
        found.sort(key=lambda r: (r["country"] != "United States",))  # free plan: US first
        return found[:10]


class Finnhub:
    """https://finnhub.io/docs/api - used when there is no Twelve Data key. The free plan has
    US quotes, company profiles and symbol search, but no price history (charts)."""

    name = "Finnhub"
    BASE = "https://finnhub.io/api/v1"
    has_history = False
    TYPES = {"Common Stock", "ETP", "ADR"}

    def __init__(self, api_key: str):
        self.api_key = api_key

    def _get(self, path: str, params: dict) -> dict:
        try:
            with http_client() as client:
                # The key goes in a header, so it never appears in a URL (or a log line).
                response = client.get(f"{self.BASE}{path}", params=params,
                                      headers={"X-Finnhub-Token": self.api_key})
            data = response.json() if response.content else {}
        except (httpx.HTTPError, ValueError):
            raise ProviderError("unreachable") from None
        if response.status_code >= 400:
            log.warning("Finnhub %s refused: HTTP %s", path, response.status_code)
            raise ProviderError("rate limited" if response.status_code == 429 else f"HTTP {response.status_code}")
        return data if isinstance(data, dict) else {}

    def _quote(self, symbol: str, profile: dict) -> dict | None:
        from app.market_stream import us_market_open

        data = self._get("/quote", {"symbol": symbol})
        if not data.get("c") and not data.get("pc"):
            return None  # Finnhub answers zeros for a symbol it doesn't know
        cap = _dec(profile.get("marketCapitalization"))
        return {
            "symbol": symbol,
            "name": profile.get("name"),
            "exchange": profile.get("exchange"),
            "currency": (profile.get("currency") or "USD").upper(),
            "price": _dec(data.get("c")),
            "change": _dec(data.get("d")),
            "percent_change": _dec(data.get("dp")),
            "open": _dec(data.get("o")),
            "high": _dec(data.get("h")),
            "low": _dec(data.get("l")),
            "previous_close": _dec(data.get("pc")),
            "volume": None,  # not part of Finnhub's quote
            "market_cap": str(Decimal(cap) * 1_000_000) if cap else None,  # given in millions
            "is_market_open": us_market_open(),
            "as_of": datetime.fromtimestamp(data["t"], UTC).isoformat() if data.get("t") else None,
        }

    def quotes(self, symbols: list[str]) -> dict[str, dict | None]:
        from app.market_stream import is_us_symbol

        result: dict[str, dict | None] = {}
        for symbol in symbols:
            if not is_us_symbol(symbol):
                result[symbol] = None  # the free plan is US only
                continue
            # One symbol is a stock page: worth a second call for the name and market cap.
            profile = self._get("/stock/profile2", {"symbol": symbol}) if len(symbols) == 1 else {}
            result[symbol] = self._quote(symbol, profile)
        return result

    def history(self, symbol: str, range_: str) -> list[dict]:
        raise MarketError("Price charts aren't available on this site.")

    def search(self, query: str) -> list[dict]:
        from app.market_stream import is_us_symbol

        data = self._get("/search", {"q": query, "exchange": "US"})
        found = []
        for item in data.get("result") or []:
            symbol = (item.get("symbol") or "").upper()
            if item.get("type") not in self.TYPES or not is_us_symbol(symbol):
                continue
            found.append({
                "symbol": symbol,
                "name": (item.get("description") or symbol).title(),
                "exchange": "US",
                "country": "United States",
                "currency": "USD",
                "type": item.get("type"),
            })
        return found[:10]


def http_client() -> httpx.Client:
    """Replaced in tests; no request ever leaves the machine there."""
    return httpx.Client(timeout=float(os.getenv("MARKET_FETCH_TIMEOUT") or 6))


def get_provider() -> MarketDataProvider | None:
    """Twelve Data when its key is set (everything, charts included); otherwise Finnhub, with
    the key the live stream uses (quotes, search and indices, no charts); otherwise none."""
    if key := os.getenv("TWELVE_DATA_API_KEY"):
        return TwelveData(key)
    if key := os.getenv("FINNHUB_API_KEY", "").strip():
        return Finnhub(key)
    return None


def has_charts(provider: MarketDataProvider | None) -> bool:
    return provider is not None and getattr(provider, "has_history", True)


def enabled() -> bool:
    return get_provider() is not None


# ---------- Request budget (the free plan's limits) ----------


class Budget:
    """Requests left this minute and today, per API process."""

    def __init__(self, per_minute: int, per_day: int):
        self.per_minute, self.per_day = per_minute, per_day
        self._minute: deque[float] = deque()
        self._day: deque[float] = deque()
        self._lock = threading.Lock()

    def take(self, wanted: int, background: bool = False) -> int:
        """Reserve up to `wanted` requests; returns how many were granted. Background
        requests can't use the last RESERVED requests of the minute."""
        minute_cap = self.per_minute - (min(RESERVED, self.per_minute - 1) if background else 0)
        now = time.monotonic()
        with self._lock:
            for calls, window in ((self._minute, 60), (self._day, 86400)):
                while calls and now - calls[0] >= window:
                    calls.popleft()
            granted = max(0, min(wanted, minute_cap - len(self._minute), self.per_day - len(self._day)))
            for _ in range(granted):
                self._minute.append(now)
                self._day.append(now)
            return granted


budget = Budget(int(os.getenv("MARKET_REQUESTS_PER_MINUTE") or 8),
                int(os.getenv("MARKET_REQUESTS_PER_DAY") or 800))
# Finnhub's free plan allows 60 a minute; 10 are left for the live stream's previous closes.
finnhub_budget = Budget(50, 50 * 60 * 24)


def _budget(provider) -> Budget:
    return finnhub_budget if isinstance(provider, Finnhub) else budget


# ---------- Cache ----------


def _now() -> datetime:
    return datetime.now(UTC)


def _cached(db: Session, key: str) -> MarketCache | None:
    return db.get(MarketCache, key)


def _fresh(entry: MarketCache | None, ttl: int) -> bool:
    if entry is None:
        return False
    fetched = entry.fetched_at if entry.fetched_at.tzinfo else entry.fetched_at.replace(tzinfo=UTC)
    return _now() - fetched < timedelta(seconds=ttl)


def _save(db: Session, key: str, payload) -> MarketCache:
    entry = db.merge(MarketCache(key=key, payload=payload, fetched_at=_now()))
    db.commit()
    return entry


# ---------- Background refresh ----------
# Cached data that has gone stale is returned at once and refreshed in a background
# thread, so a slow or rate-limited provider never holds up a page. Only data that has
# never been fetched is fetched while the request waits.

log = logging.getLogger(__name__)
_refreshing: set[str] = set()
_refresh_lock = threading.Lock()
_threads: list[threading.Thread] = []


def _refresh_later(db: Session, key: str, job) -> None:
    """Run job(session) in a thread with its own session (same database), once per key."""
    with _refresh_lock:
        if key in _refreshing:
            return
        _refreshing.add(key)
    new_session = sessionmaker(bind=db.get_bind())

    def run():
        try:
            with new_session() as session:
                job(session)
        except Exception:  # a failed refresh just leaves the stale data in place
            log.exception("market refresh failed: %s", key)
        finally:
            with _refresh_lock:
                _refreshing.discard(key)

    thread = threading.Thread(target=run, name=f"market-refresh:{key}", daemon=True)
    with _refresh_lock:
        _threads[:] = [t for t in _threads if t.is_alive()]
        _threads.append(thread)
    thread.start()


def wait_for_refreshes(timeout: float = 10) -> None:
    """Wait for background refreshes to finish (tests, and shutdown)."""
    with _refresh_lock:
        threads = list(_threads)
    for thread in threads:
        thread.join(timeout)


def _provider() -> MarketDataProvider:
    provider = get_provider()
    if provider is None:
        raise MarketDisabled("Market data isn't set up on this site.")
    return provider


def check_symbol(symbol: str) -> str:
    symbol = symbol.strip().upper()
    if not SYMBOL_RE.match(symbol):
        raise SymbolNotFound(f"{symbol!r} isn't a valid symbol.")
    return symbol


# ---------- What the API uses ----------


def _fetch_quotes(db: Session, provider: MarketDataProvider, symbols: list[str],
                  background: bool) -> tuple[dict[str, MarketCache], set[str]]:
    """Ask the provider (within the request budget); save what comes back."""
    granted = _budget(provider).take(len(symbols), background) if symbols else 0
    if not granted:
        return {}, set()
    try:
        fetched = provider.quotes(symbols[:granted])
    except ProviderError:
        return {}, set()
    saved = {s: _save(db, f"quote:{s}", q) for s, q in fetched.items() if q is not None}
    return saved, {s for s, q in fetched.items() if q is None}


def _quotes(db: Session, symbols: list[str], background: bool = False,
            ttl: int = QUOTE_TTL) -> tuple[dict[str, dict], set[str]]:
    """(quotes found, symbols the provider said don't exist)."""
    provider = _provider()
    entries = {s: _cached(db, f"quote:{s}") for s in symbols}
    missing = [s for s, e in entries.items() if e is None]
    stale = [s for s, e in entries.items() if e is not None and not _fresh(e, ttl)]
    if stale:
        _refresh_later(db, "quotes:" + ",".join(sorted(stale)),
                       lambda session: _fetch_quotes(session, provider, stale, True))
    saved, unknown = _fetch_quotes(db, provider, missing, background)
    entries.update(saved)
    result = {
        symbol: {**entry.payload, "updated_at": entry.fetched_at, "stale": not _fresh(entry, ttl)}
        for symbol, entry in entries.items()
        if entry is not None
    }
    return result, unknown


def quotes(db: Session, symbols: list[str], background: bool = True) -> dict[str, dict]:
    """{symbol: quote + updated_at + stale}; symbols with no data at all are left out."""
    return _quotes(db, symbols, background)[0]


def quote(db: Session, symbol: str) -> dict:
    symbol = check_symbol(symbol)
    found, unknown = _quotes(db, [symbol])
    if symbol in found:
        return found[symbol]
    if symbol in unknown:
        raise SymbolNotFound(f"No quote for {symbol}.")
    raise MarketError("Market data is unavailable right now. Try again shortly.")


def history(db: Session, symbol: str, range_: str, background: bool = False) -> dict:
    symbol = check_symbol(symbol)
    if range_ not in RANGES:
        raise MarketError(f"range must be one of {', '.join(RANGES)}.")
    provider = _provider()
    if not has_charts(provider):
        raise MarketError("Price charts aren't available on this site.")
    key = f"history:{symbol}:{range_}"
    entry = _cached(db, key)

    def fetch(session: Session, background: bool) -> MarketCache | None:
        if not _budget(provider).take(1, background):
            return None
        try:
            return _save(session, key, provider.history(symbol, range_))
        except ProviderError:
            return None

    if entry is None:
        entry = fetch(db, background)
    elif not _fresh(entry, HISTORY_TTL[range_]):
        _refresh_later(db, key, lambda session: fetch(session, True))
    if entry is None:
        raise MarketError("Price history is unavailable right now. Try again shortly.")
    return {"symbol": symbol, "range": range_, "points": entry.payload,
            "updated_at": entry.fetched_at, "stale": not _fresh(entry, HISTORY_TTL[range_])}


def search(db: Session, query: str) -> list[dict]:
    provider = _provider()
    key = f"search:{query.strip().lower()[:100]}"
    entry = _cached(db, key)

    def fetch(session: Session, background: bool) -> MarketCache | None:
        if not _budget(provider).take(1, background):
            return None
        try:
            return _save(session, key, provider.search(query.strip()))
        except ProviderError:
            return None

    if entry is None:
        entry = fetch(db, False)
    elif not _fresh(entry, SEARCH_TTL):
        _refresh_later(db, key, lambda session: fetch(session, True))
    if entry is None:
        raise MarketError("Search is unavailable right now. Try again shortly.")
    return entry.payload


def indices(db: Session) -> list[dict]:
    found = _quotes(db, [etf for _, etf, _ in INDICES], background=True, ttl=INDEX_TTL)[0]
    return [{"name": name, "symbol": etf, "tracks": tracks, "quote": found.get(etf)}
            for name, etf, tracks in INDICES]
