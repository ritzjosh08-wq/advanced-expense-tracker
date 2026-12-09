"""Live US prices: the Finnhub stream (with a fake connection, no network) and /market/live."""

import asyncio
import json
import time
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi.websockets import WebSocketDisconnect

from app import market_stream
from app.market_stream import MarketStream, Throttle, Tick, us_market_open
from app.models import MarketCache, Trade, User, WatchlistItem
from tests.conftest import TestingSessionLocal

# ---------- Fakes ----------


class FakeUpstream:
    """Stands in for the Finnhub WebSocket."""

    def __init__(self):
        self.sent: list[dict] = []
        self.incoming: asyncio.Queue = asyncio.Queue()

    async def send(self, message: str) -> None:
        self.sent.append(json.loads(message))

    def __aiter__(self):
        return self

    async def __anext__(self):
        message = await self.incoming.get()
        if message is None:  # the server hangs up
            raise StopAsyncIteration
        return message


class FakeConnect:
    """Each call takes the next outcome: an exception to raise, or a FakeUpstream to use."""

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.urls: list[str] = []

    def __call__(self, url):
        self.urls.append(url)
        outcome = self.outcomes.pop(0)

        @asynccontextmanager
        async def session():
            if isinstance(outcome, Exception):
                raise outcome
            yield outcome

        return session()


class FakeSleep:
    def __init__(self):
        self.delays: list[float] = []

    async def __call__(self, seconds):
        self.delays.append(seconds)
        await asyncio.sleep(0)


def add_user(email: str) -> int:
    with TestingSessionLocal() as db:
        user = User(email=email, hashed_password="x", title="Mr", first_name="A", last_name="B",
                    occupation="employee")
        db.add(user)
        db.commit()
        return user.id


def watch(user_id: int, *symbols: str) -> None:
    with TestingSessionLocal() as db:
        db.add_all(WatchlistItem(user_id=user_id, symbol=s) for s in symbols)
        db.commit()


def buy(user_id: int, symbol: str) -> None:
    with TestingSessionLocal() as db:
        db.add(Trade(user_id=user_id, symbol=symbol, side="buy", quantity=1, price=100, currency="USD",
                     trade_date=date(2026, 12, 1)))
        db.commit()


def cache_quote(symbol: str, previous_close: str = "100") -> None:
    with TestingSessionLocal() as db:
        db.merge(MarketCache(key=f"quote:{symbol}", fetched_at=datetime.now(UTC) - timedelta(hours=1), payload={
            "symbol": symbol, "name": symbol, "exchange": "NASDAQ", "currency": "USD", "price": "99",
            "change": "-1", "percent_change": "-1", "open": "100", "high": "101", "low": "98",
            "previous_close": previous_close, "volume": "1", "market_cap": None,
            "is_market_open": False, "as_of": "2026-12-08",
        }))
        db.commit()


def trade_message(*trades: tuple[str, float, int]) -> str:
    return json.dumps({"type": "trade", "data": [{"s": s, "p": p, "t": t, "v": 1} for s, p, t in trades]})


def make_stream(**kwargs) -> MarketStream:
    kwargs.setdefault("fetch_quote", lambda key, symbol: {})  # no network
    kwargs.setdefault("pace", 0)
    return MarketStream("secret-key", session_factory=TestingSessionLocal, **kwargs)


class FakeQuotes:
    """Finnhub's REST /quote."""

    def __init__(self, **quotes):
        self.quotes = quotes
        self.calls: list[str] = []

    def __call__(self, key, symbol):
        assert key == "secret-key"
        self.calls.append(symbol)
        quote = self.quotes.get(symbol)
        if isinstance(quote, Exception):
            raise quote
        return quote or {"c": 0, "pc": 0, "t": 0}  # what Finnhub sends for an unknown symbol


# ---------- US market hours ----------


@pytest.mark.parametrize("when, is_open", [
    (datetime(2026, 12, 7, 14, 30, tzinfo=UTC), True),    # Monday 9:30 in New York (14:30 UK)
    (datetime(2026, 12, 7, 14, 29, tzinfo=UTC), False),   # a minute before the open
    (datetime(2026, 12, 7, 20, 59, tzinfo=UTC), True),    # 15:59 in New York
    (datetime(2026, 12, 7, 21, 0, tzinfo=UTC), False),    # 16:00: closed
    (datetime(2026, 12, 12, 15, 0, tzinfo=UTC), False),   # Saturday
    (datetime(2026, 12, 25, 15, 0, tzinfo=UTC), False),   # Christmas Day
    (datetime(2026, 7, 6, 13, 30, tzinfo=UTC), True),     # summer: 9:30 New York is 13:30 UTC
])
def test_us_market_hours(when, is_open):
    assert us_market_open(when) is is_open


def test_only_us_symbols_are_streamed():
    assert market_stream.is_us_symbol("AAPL") and market_stream.is_us_symbol("BRK.B")
    assert not market_stream.is_us_symbol("VOD:LSE") and not market_stream.is_us_symbol("^GSPC")


# ---------- Throttling ----------


def test_throttle_sends_at_most_once_a_second_per_symbol():
    now = [0.0]
    throttle = Throttle(1.0, clock=lambda: now[0])
    assert throttle.offer("AAPL") is True
    assert throttle.offer("AAPL") is False  # held
    assert throttle.offer("MSFT") is True  # other symbols aren't held up
    assert throttle.wait() == pytest.approx(1.0)
    now[0] = 0.5
    assert throttle.due() == []
    now[0] = 1.0
    assert throttle.due() == ["AAPL"]
    assert throttle.wait() is None


# ---------- Messages from Finnhub ----------


def test_trades_keep_the_newest_price_per_symbol():
    stream = make_stream()
    stream.handle(trade_message(("AAPL", 101, 1000), ("AAPL", 103, 3000), ("AAPL", 102, 2000), ("MSFT", 400, 1000)))
    stream.handle(trade_message(("AAPL", 99, 500)))  # older than what we have
    stream.handle('{"type": "ping"}')
    stream.handle("not json")
    stream.handle(trade_message(("AAPL", -1, 9000), ("", 5, 9000)))  # nonsense is ignored
    assert stream.latest["AAPL"].price == Decimal("103")
    assert stream.latest["MSFT"].price == Decimal("400")


def test_tick_message_has_the_change_since_the_previous_close():
    stream = make_stream()
    stream.previous_close["AAPL"] = Decimal("100")
    stream.publish(Tick("AAPL", Decimal("102.5"), 1_765_000_000))
    message = stream.tick_message("AAPL")
    assert message["price"] == "102.5" and message["change"] == "2.5" and message["change_percent"] == "2.50"
    assert message["time"].startswith("2025-12-06T")
    stream.publish(Tick("NVDA", Decimal("10"), 1))
    assert stream.tick_message("NVDA")["change"] is None  # no previous close known
    assert stream.tick_message("TSLA") is None


# ---------- Which symbols, and the cache ----------


def test_wanted_symbols_are_us_only_most_used_first_and_at_most_50(anon_client):
    a, b, c = add_user("a@example.com"), add_user("b@example.com"), add_user("c@example.com")
    watch(a, "MSFT", "AAPL", "VOD:LSE")
    watch(b, "AAPL")
    buy(b, "MSFT")
    buy(b, "MSFT")  # the same user twice counts once
    buy(c, "AAPL")
    watch(c, *[a + b for a in "QXY" for b in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"][:60])
    cache_quote("AAPL", previous_close="190")

    stream = make_stream()
    wanted = stream.wanted_symbols()
    assert wanted[:2] == ["AAPL", "MSFT"]  # 3 users, then 2
    assert "VOD:LSE" not in wanted and len(wanted) == 50
    assert stream.previous_close["AAPL"] == Decimal("190")


def test_latest_prices_are_written_to_the_cached_quotes(anon_client):
    cache_quote("AAPL", previous_close="100")
    stream = make_stream()
    stream.previous_close["AAPL"] = Decimal("100")
    stream.publish(Tick("AAPL", Decimal("104"), time.time()))
    stream.publish(Tick("MSFT", Decimal("400"), time.time()))  # no cached quote: left for REST

    assert stream.save_to_cache() == 1
    assert stream.save_to_cache() == 0  # nothing new
    with TestingSessionLocal() as db:
        entry = db.get(MarketCache, "quote:AAPL")
        assert (entry.payload["price"], entry.payload["change"], entry.payload["percent_change"]) == ("104", "4", "4.00")
        assert entry.payload["name"] == "AAPL"  # the rest of the quote is kept
        fetched = entry.fetched_at if entry.fetched_at.tzinfo else entry.fetched_at.replace(tzinfo=UTC)
        assert datetime.now(UTC) - fetched < timedelta(minutes=1)
        assert db.get(MarketCache, "quote:MSFT") is None


def test_rest_quotes_use_the_streamed_price(client, anon_client, monkeypatch):
    from tests.test_market import FakeProvider

    fake = FakeProvider()
    monkeypatch.setattr(market_stream, "stream", None)
    monkeypatch.setattr("app.market_data.get_provider", lambda: fake)
    client.get("/market/quote/AAPL")
    calls = len(fake.calls)
    stream = make_stream()
    stream.publish(Tick("AAPL", Decimal("123.45"), time.time()))
    stream.save_to_cache()
    body = client.get("/market/quote/AAPL").json()
    assert Decimal(body["price"]) == Decimal("123.45") and body["stale"] is False
    assert len(fake.calls) == calls  # served from the cache, no provider call


# ---------- The upstream connection ----------


def test_subscribes_follows_changes_and_unsubscribes(anon_client):
    user = add_user("a@example.com")
    watch(user, "AAPL")

    async def scenario():
        upstream = FakeUpstream()
        stream = make_stream(connect=FakeConnect(upstream))
        task = asyncio.create_task(stream.run(max_attempts=1))
        while not stream.connected:
            await asyncio.sleep(0.01)
        assert upstream.sent == [{"type": "subscribe", "symbol": "AAPL"}]

        watch(user, "MSFT")
        with TestingSessionLocal() as db:
            db.query(WatchlistItem).filter_by(symbol="AAPL").delete()
            db.commit()
        stream.symbols_changed()
        for _ in range(100):
            if len(upstream.sent) == 3:
                break
            await asyncio.sleep(0.02)
        assert upstream.sent[1:] == [{"type": "unsubscribe", "symbol": "AAPL"},
                                     {"type": "subscribe", "symbol": "MSFT"}]

        await upstream.incoming.put(trade_message(("MSFT", 401, 1000)))
        await upstream.incoming.put(None)  # Finnhub hangs up
        await task
        return stream

    stream = asyncio.run(scenario())
    assert stream.latest["MSFT"].price == Decimal("401")
    assert stream.connected is False


def test_reconnects_with_exponential_backoff(anon_client):
    user = add_user("a@example.com")
    watch(user, "AAPL")

    async def scenario():
        second = FakeUpstream()
        await second.incoming.put(None)
        connect = FakeConnect(OSError("down"), OSError("still down"), second, OSError("down again"))
        sleep = FakeSleep()
        stream = make_stream(connect=connect, sleep=sleep)
        await stream.run(max_attempts=4)
        return connect, sleep, second

    connect, sleep, second = asyncio.run(scenario())
    assert len(connect.urls) == 4
    assert [d / 2 ** i for i, d in enumerate(sleep.delays)] == [pytest.approx(1.1, abs=0.1)] * 4  # doubles, +0-20% jitter
    assert all(2 ** i <= d <= 1.2 * 2 ** i for i, d in enumerate(sleep.delays))
    assert second.sent == [{"type": "subscribe", "symbol": "AAPL"}]  # resubscribed after reconnecting
    assert connect.urls[0].endswith("?token=secret-key")


def test_backoff_stops_growing_at_a_minute(anon_client):
    async def scenario():
        sleep = FakeSleep()
        stream = make_stream(connect=FakeConnect(*[OSError("down")] * 9), sleep=sleep)
        await stream.run(max_attempts=9)
        return sleep.delays

    delays = asyncio.run(scenario())
    assert max(delays) <= 60 * 1.2 and round(delays[-1] / 1.2) <= 60


def test_without_a_key_the_stream_never_starts(monkeypatch):
    monkeypatch.setenv("FINNHUB_API_KEY", "")

    async def scenario():
        market_stream.start()
        return market_stream.stream

    assert asyncio.run(scenario()) is None


# ---------- /market/live ----------


@pytest.fixture
def live(monkeypatch):
    stream = make_stream()
    stream.connected = True
    monkeypatch.setattr(market_stream, "stream", stream)
    return stream


def token_of(client) -> str:
    return client.headers["Authorization"].removeprefix("Bearer ")


def user_id_of(email="test@example.com") -> int:
    with TestingSessionLocal() as db:
        return db.query(User).filter_by(email=email).one().id


def connect_live(client):
    ws = client.websocket_connect("/market/live")
    session = ws.__enter__()
    session.send_json({"type": "auth", "token": token_of(client)})
    ready = session.receive_json()
    assert ready["type"] == "ready"
    return ws, session, ready


@pytest.mark.parametrize("first", [{"type": "auth", "token": "not-a-jwt"}, {"type": "auth"}, {"hello": 1}])
def test_live_needs_a_valid_token_first(client, live, first):
    with client.websocket_connect("/market/live") as ws:
        ws.send_json(first)
        assert ws.receive_json()["type"] == "error"
        with pytest.raises(WebSocketDisconnect) as closed:
            ws.receive_json()
    assert closed.value.code == 4401


def test_live_refuses_other_websites(client, live):
    with pytest.raises(WebSocketDisconnect) as closed:
        with client.websocket_connect("/market/live", headers={"origin": "https://evil.example"}) as ws:
            ws.receive_json()
    assert closed.value.code == 1008


def test_live_allows_the_frontend_origin(client, live):
    with client.websocket_connect("/market/live", headers={"origin": "http://localhost:5173"}) as ws:
        ws.send_json({"type": "auth", "token": token_of(client)})
        assert ws.receive_json()["type"] == "ready"


def test_only_your_own_us_symbols_are_streamed(client, live):
    me = user_id_of()
    watch(me, "AAPL", "VOD:LSE")
    buy(me, "MSFT")
    other = add_user("other@example.com")
    watch(other, "TSLA")
    live.previous_close["AAPL"] = Decimal("100")
    live.publish(Tick("AAPL", Decimal("101"), time.time()))  # known before subscribing

    ws, session, ready = connect_live(client)
    try:
        assert ready["status"]["live"] is True
        session.send_json({"type": "subscribe", "symbols": ["aapl", "MSFT", "TSLA", "VOD:LSE"]})
        reply = session.receive_json()
        assert reply == {"type": "subscribed", "symbols": ["AAPL", "MSFT"], "rejected": ["TSLA", "VOD:LSE"]}
        snapshot = session.receive_json()
        assert (snapshot["type"], snapshot["symbol"], snapshot["price"], snapshot["change"]) == ("tick", "AAPL", "101", "1")

        live.publish(Tick("TSLA", Decimal("300"), time.time()))  # not yours: never sent
        time.sleep(1.1)
        live.publish(Tick("MSFT", Decimal("402"), time.time()))
        tick = session.receive_json()
        assert (tick["symbol"], tick["price"]) == ("MSFT", "402")
    finally:
        ws.__exit__(None, None, None)


def test_ticks_are_throttled_to_one_a_second_with_the_newest_price(client, live):
    watch(user_id_of(), "AAPL")
    ws, session, _ = connect_live(client)
    try:
        session.send_json({"type": "subscribe", "symbols": ["AAPL"]})
        assert session.receive_json()["type"] == "subscribed"
        start = time.time()
        live.publish(Tick("AAPL", Decimal("101"), start))
        first = session.receive_json()
        first_at = time.time()
        assert (first["type"], first["price"]) == ("tick", "101")  # the first one goes at once
        for n, price in enumerate(["102", "103", "104", "105"], start=1):
            live.publish(Tick("AAPL", Decimal(price), start + n / 100))
        second = session.receive_json()
        gap = time.time() - first_at
        assert (second["type"], second["price"]) == ("tick", "105")  # newest wins; 102-104 dropped
        assert gap >= 0.8  # one per second per symbol
    finally:
        ws.__exit__(None, None, None)


def test_status_changes_reach_the_browser(client, live):
    ws, session, _ = connect_live(client)
    try:
        session.send_json({"type": "subscribe", "symbols": []})
        assert session.receive_json()["type"] == "subscribed"
        live._set_connected(False)  # Finnhub dropped
        message = session.receive_json()
        assert message["type"] == "status" and message["status"]["live"] is False
    finally:
        ws.__exit__(None, None, None)


def test_without_the_stream_the_page_falls_back_to_delayed_quotes(client, monkeypatch):
    monkeypatch.setattr(market_stream, "stream", None)
    watch(user_id_of(), "AAPL")
    ws, session, ready = connect_live(client)
    try:
        assert ready["status"]["live"] is False and ready["status"]["provider"] is None
        session.send_json({"type": "subscribe", "symbols": ["AAPL"]})
        assert session.receive_json() == {"type": "subscribed", "symbols": ["AAPL"], "rejected": []}
    finally:
        ws.__exit__(None, None, None)
    status = client.get("/market/status").json()
    assert status["live"] is False


def test_watchlist_changes_update_the_subscriptions(client, monkeypatch):
    calls = []
    monkeypatch.setattr(market_stream, "symbols_changed", lambda: calls.append(1))
    from tests.test_market import FakeProvider

    monkeypatch.setattr("app.market_data.get_provider", lambda: FakeProvider())
    assert client.post("/market/watchlist", json={"symbol": "AAPL"}).status_code == 201
    assert client.delete("/market/watchlist/AAPL").status_code == 204
    assert len(calls) == 2


# ---------- Previous close from Finnhub's REST quote ----------


def test_previous_close_and_last_price_come_from_finnhub(anon_client):
    quotes = FakeQuotes(AAPL={"c": 102, "pc": 100, "t": 1_765_000_000})
    stream = make_stream(fetch_quote=quotes)
    assert stream.load_previous_closes({"AAPL"}) == 1
    assert stream.previous_close["AAPL"] == Decimal("100")
    message = stream.tick_message("AAPL")  # the last price is known before any trade arrives
    assert (message["price"], message["change"], message["change_percent"]) == ("102", "2", "2.00")

    stream.handle(trade_message(("AAPL", 105, 1_765_000_100_000)))
    assert stream.tick_message("AAPL")["change_percent"] == "5.00"


def test_previous_close_is_fetched_once_per_session(anon_client, monkeypatch):
    quotes = FakeQuotes(AAPL={"c": 102, "pc": 100, "t": 1})
    stream = make_stream(fetch_quote=quotes)
    session = [(date(2026, 12, 9), False)]
    monkeypatch.setattr(market_stream, "_session_key", lambda: session[0])
    stream.load_previous_closes({"AAPL"})
    stream.load_previous_closes({"AAPL"})
    assert quotes.calls == ["AAPL"]
    session[0] = (date(2026, 12, 9), True)  # the market opens: yesterday's close may have rolled
    quotes.quotes["AAPL"] = {"c": 103, "pc": 102, "t": 2}
    stream.load_previous_closes({"AAPL"})
    assert quotes.calls == ["AAPL", "AAPL"] and stream.previous_close["AAPL"] == Decimal("102")


def test_finnhub_previous_close_beats_the_cached_one(anon_client):
    user = add_user("a@example.com")
    watch(user, "AAPL")
    cache_quote("AAPL", previous_close="90")
    stream = make_stream(fetch_quote=FakeQuotes(AAPL={"c": 101, "pc": 100, "t": 1}))
    stream.load_previous_closes({"AAPL"})
    stream.wanted_symbols()
    assert stream.previous_close["AAPL"] == Decimal("100")


def test_failed_or_unknown_quotes_are_retried_and_never_log_the_key(anon_client, caplog):
    quotes = FakeQuotes(AAPL=OSError("https://finnhub.io/api/v1/quote?token=secret-key"))
    stream = make_stream(fetch_quote=quotes)
    stream.load_previous_closes({"AAPL", "NOPE"})
    assert "AAPL" not in stream.previous_close and "NOPE" not in stream.previous_close
    assert "secret-key" not in caplog.text
    stream.load_previous_closes({"AAPL", "NOPE"})
    assert sorted(quotes.calls) == ["AAPL", "AAPL", "NOPE", "NOPE"]  # tried again


def test_subscribing_fetches_the_previous_close(anon_client):
    user = add_user("a@example.com")
    watch(user, "AAPL")
    quotes = FakeQuotes(AAPL={"c": 101, "pc": 100, "t": 1})

    async def scenario():
        upstream = FakeUpstream()
        await upstream.incoming.put(None)
        stream = make_stream(connect=FakeConnect(upstream), fetch_quote=quotes)
        await stream.run(max_attempts=1)
        return stream

    stream = asyncio.run(scenario())
    assert quotes.calls == ["AAPL"] and stream.previous_close["AAPL"] == Decimal("100")


def test_request_urls_with_api_keys_are_never_logged():
    import logging

    import app.main  # noqa: F401  (sets up logging)

    assert not logging.getLogger("httpx").isEnabledFor(logging.INFO)
    assert not logging.getLogger("httpcore").isEnabledFor(logging.INFO)
