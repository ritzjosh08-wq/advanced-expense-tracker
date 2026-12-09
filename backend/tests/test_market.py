"""Markets: a fake provider stands in for Twelve Data, so no request leaves the machine."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import httpx
import pytest

from app import market_data
from app.models import MarketCache
from tests.conftest import TestingSessionLocal


def make_quote(symbol: str, price: str = "100", change: str = "1.5", currency: str = "USD") -> dict:
    return {
        "symbol": symbol, "name": f"{symbol} Inc", "exchange": "NASDAQ", "currency": currency,
        "price": price, "change": change, "percent_change": "1.52", "open": "99", "high": "101",
        "low": "98", "previous_close": "98.5", "volume": "1200000", "market_cap": None,
        "is_market_open": True, "as_of": "2026-12-07",
    }


class FakeProvider:
    name = "Fake"

    def __init__(self):
        etfs = {etf: "100" for _, etf, _ in market_data.INDICES}
        self.prices: dict[str, str] = {**etfs, "AAPL": "100", "MSFT": "400", "VOD:LSE": "70"}
        self.calls: list[tuple] = []
        self.down = False

    def _check(self):
        if self.down:
            raise market_data.ProviderError("down")

    def quotes(self, symbols):
        self.calls.append(("quotes", tuple(symbols)))
        self._check()
        return {s: make_quote(s, self.prices[s], currency="GBP" if s.endswith(":LSE") else "USD")
                if s in self.prices else None for s in symbols}

    def history(self, symbol, range_):
        self.calls.append(("history", symbol, range_))
        self._check()
        if symbol not in self.prices:
            raise market_data.SymbolNotFound(f"No price history for {symbol}.")
        return [{"time": "2026-12-01", "close": "98"}, {"time": "2026-12-02", "close": "100"}]

    def search(self, query):
        self.calls.append(("search", query))
        self._check()
        return [{"symbol": "AAPL", "name": "Apple Inc", "exchange": "NASDAQ", "country": "United States",
                 "currency": "USD", "type": "Common Stock"}]


@pytest.fixture
def provider(monkeypatch):
    fake = FakeProvider()
    monkeypatch.setattr(market_data, "get_provider", lambda: fake)
    monkeypatch.setattr(market_data, "budget", market_data.Budget(per_minute=50, per_day=500))
    yield fake
    market_data.wait_for_refreshes()  # before the tables are dropped for the next test


def age_cache(seconds: int) -> None:
    with TestingSessionLocal() as db:
        for entry in db.query(MarketCache):
            entry.fetched_at = datetime.now(UTC) - timedelta(seconds=seconds)
        db.commit()


# ---------- Without a provider ----------


def test_market_needs_sign_in(anon_client):
    assert anon_client.get("/market/indices").status_code == 401


def test_without_a_key_market_data_is_off_but_trades_still_work(client, monkeypatch):
    monkeypatch.delenv("TWELVE_DATA_API_KEY", raising=False)
    status = client.get("/market/status").json()
    assert (status["enabled"], status["provider"], status["live"]) == (False, None, False)
    response = client.get("/market/quote/AAPL")
    assert response.status_code == 503
    assert "isn't set up" in response.json()["detail"]

    trade = {"symbol": "aapl", "side": "buy", "quantity": "2", "price": "150", "currency": "USD",
             "trade_date": "2026-12-01"}
    assert client.post("/market/trades", json=trade).status_code == 201
    holding = client.get("/market/portfolio").json()["holdings"][0]
    assert holding["symbol"] == "AAPL"
    assert Decimal(holding["price"]) == 150  # last trade price
    assert holding["price_from_quote"] is False


def test_status_names_the_provider(client, provider):
    status = client.get("/market/status").json()
    assert (status["enabled"], status["provider"]) == (True, "Fake")
    assert status["live"] is False and status["live_provider"] is None  # no Finnhub key in tests
    assert isinstance(status["us_market_open"], bool)


# ---------- Quotes, cache and fallbacks ----------


def test_quote_is_cached(client, provider):
    first = client.get("/market/quote/aapl")
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["symbol"] == "AAPL"
    assert Decimal(body["price"]) == 100
    assert body["stale"] is False
    assert body["market_cap"] is None

    client.get("/market/quote/AAPL")
    assert provider.calls == [("quotes", ("AAPL",))]


def test_old_quote_is_returned_at_once_and_refreshed_in_the_background(client, provider):
    client.get("/market/quote/AAPL")
    age_cache(3600)
    provider.prices["AAPL"] = "105"
    stale = client.get("/market/quote/AAPL").json()
    assert (Decimal(stale["price"]), stale["stale"]) == (100, True)  # no waiting on the provider

    market_data.wait_for_refreshes()
    fresh = client.get("/market/quote/AAPL").json()
    assert (Decimal(fresh["price"]), fresh["stale"]) == (105, False)
    assert len(provider.calls) == 2


def test_a_slow_provider_never_blocks_cached_data(client, provider, monkeypatch):
    import threading
    import time

    client.get("/market/history/AAPL", params={"range": "1M"})
    age_cache(24 * 3600)
    release = threading.Event()
    original = provider.history
    monkeypatch.setattr(provider, "history", lambda *a: (release.wait(5), original(*a))[1])

    started = time.perf_counter()
    body = client.get("/market/history/AAPL", params={"range": "1M"}).json()
    assert time.perf_counter() - started < 1
    assert body["stale"] is True
    release.set()


def test_one_background_refresh_per_item(client, provider):
    client.get("/market/quote/AAPL")
    age_cache(3600)
    for _ in range(3):
        client.get("/market/quote/AAPL")
    market_data.wait_for_refreshes()
    assert len(provider.calls) == 2  # the first fetch, then a single refresh


def test_old_quote_is_served_as_stale_when_the_provider_is_down(client, provider):
    client.get("/market/quote/AAPL")
    age_cache(3600)
    provider.down = True
    body = client.get("/market/quote/AAPL").json()
    assert Decimal(body["price"]) == 100
    assert body["stale"] is True


def test_no_cache_and_provider_down_is_503(client, provider):
    provider.down = True
    assert client.get("/market/quote/AAPL").status_code == 503


def test_unknown_symbol_is_404(client, provider):
    assert client.get("/market/quote/NOPE").status_code == 404


def test_invalid_symbol_is_404(client, provider):
    assert client.get("/market/quote/no%20way!").status_code == 404
    assert provider.calls == []


def test_request_budget_is_respected(client, provider, monkeypatch):
    monkeypatch.setattr(market_data, "budget", market_data.Budget(per_minute=1, per_day=100))
    assert client.get("/market/quote/AAPL").status_code == 200
    assert client.get("/market/quote/MSFT").status_code == 503  # over the limit, nothing cached
    assert client.get("/market/quote/AAPL").status_code == 200  # cached
    assert len(provider.calls) == 1


def test_budget_counts_per_minute_and_day():
    budget = market_data.Budget(per_minute=3, per_day=4)
    assert budget.take(2) == 2
    assert budget.take(5) == 1
    assert budget.take(1) == 0


def test_background_loads_leave_requests_for_clicks():
    budget = market_data.Budget(per_minute=8, per_day=800)
    assert budget.take(8, background=True) == 8 - market_data.RESERVED
    assert budget.take(1, background=True) == 0
    assert budget.take(5) == market_data.RESERVED


def test_watchlist_cannot_starve_a_chart(client, provider, monkeypatch):
    monkeypatch.setattr(market_data, "budget", market_data.Budget(per_minute=4, per_day=100))
    for symbol in ("AAPL", "MSFT", "VOD:LSE"):
        client.post("/market/watchlist", json={"symbol": symbol})
    client.get("/market/watchlist")  # background: uses at most 4 - RESERVED
    assert client.get("/market/history/AAPL", params={"range": "1Y"}).status_code == 200


def test_indices_use_etf_proxies(client, provider):
    body = client.get("/market/indices").json()
    assert [i["name"] for i in body] == [name for name, _, _ in market_data.INDICES]
    assert body[1]["symbol"] == "SPY"
    assert Decimal(body[1]["quote"]["price"]) == 100
    assert provider.calls == [("quotes", tuple(etf for _, etf, _ in market_data.INDICES))]


def test_search_is_cached(client, provider):
    assert client.get("/market/search", params={"q": "apple"}).json()[0]["symbol"] == "AAPL"
    client.get("/market/search", params={"q": " Apple "})
    assert provider.calls == [("search", "apple")]


def test_history(client, provider):
    body = client.get("/market/history/AAPL", params={"range": "6M"}).json()
    assert body["range"] == "6M"
    assert [Decimal(p["close"]) for p in body["points"]] == [98, 100]
    assert client.get("/market/history/AAPL", params={"range": "3D"}).status_code == 422
    assert client.get("/market/history/NOPE").status_code == 404


# ---------- Watchlist ----------


def test_watchlist(client, provider, register_and_login):
    assert client.post("/market/watchlist", json={"symbol": "aapl", "name": "Apple"}).status_code == 201
    assert client.post("/market/watchlist", json={"symbol": "AAPL"}).status_code == 409
    client.post("/market/watchlist", json={"symbol": "MSFT"})

    items = client.get("/market/watchlist").json()
    assert [i["symbol"] for i in items] == ["AAPL", "MSFT"]
    assert Decimal(items[1]["quote"]["price"]) == 400
    assert provider.calls == [("quotes", ("AAPL", "MSFT"))]  # one request for the list

    other = register_and_login("other@example.com")
    assert client.get("/market/watchlist", headers=other).json() == []
    assert client.delete("/market/watchlist/AAPL", headers=other).status_code == 404

    assert client.delete("/market/watchlist/aapl").status_code == 204
    assert [i["symbol"] for i in client.get("/market/watchlist").json()] == ["MSFT"]


# ---------- Trades and portfolio ----------


def trade(client, side, quantity, price, fees="0", day="2026-12-01", symbol="AAPL", currency="USD"):
    return client.post("/market/trades", json={
        "symbol": symbol, "side": side, "quantity": quantity, "price": price, "fees": fees,
        "currency": currency, "trade_date": day,
    })


def test_portfolio_average_cost_and_profit(client, provider):
    trade(client, "buy", "10", "100", fees="5", day="2026-11-01")
    trade(client, "buy", "10", "120", day="2026-11-10")
    trade(client, "sell", "5", "130", fees="2", day="2026-11-20")
    provider.prices["AAPL"] = "140"

    body = client.get("/market/portfolio").json()
    holding = body["holdings"][0]
    assert Decimal(holding["quantity"]) == 15
    assert Decimal(holding["average_cost"]) == Decimal("110.25")  # (1005 + 1200) / 20
    assert Decimal(holding["market_value"]) == 2100
    assert Decimal(holding["cost"]) == Decimal("1653.75")
    assert Decimal(holding["unrealised"]) == Decimal("446.25")
    assert Decimal(holding["realised"]) == Decimal("96.75")  # (130 - 110.25) * 5 - 2
    assert Decimal(holding["day_change"]) == Decimal("22.50")  # 15 * 1.5
    assert Decimal(holding["allocation"]) == 100

    # Totals in the base currency (GBP): 0.85 / 1.10 GBP per dollar.
    assert body["base_currency"] == "GBP"
    assert Decimal(body["total_value"]) == Decimal("1622.73")
    assert Decimal(body["realised"]) == Decimal("74.76")


def test_allocation_across_currencies(client, provider):
    trade(client, "buy", "1", "400", symbol="MSFT")
    trade(client, "buy", "10", "70", symbol="VOD:LSE", currency="GBP")
    body = client.get("/market/portfolio").json()
    by_symbol = {h["symbol"]: h for h in body["holdings"]}
    # MSFT: 400 USD = 309.09 GBP; VOD: 700 GBP
    assert Decimal(by_symbol["VOD:LSE"]["allocation"]) == Decimal("69.37")
    assert Decimal(by_symbol["MSFT"]["allocation"]) == Decimal("30.63")
    assert body["holdings"][0]["symbol"] == "VOD:LSE"  # largest first


def test_selling_more_than_held_is_rejected(client, provider):
    trade(client, "buy", "5", "100", day="2026-12-02")
    response = trade(client, "sell", "5", "100", day="2026-12-01")  # before the buy
    assert response.status_code == 422
    assert "fewer than" in response.json()["detail"]
    assert trade(client, "sell", "6", "100", day="2026-12-03").status_code == 422
    assert trade(client, "sell", "5", "100", day="2026-12-03").status_code == 201


def test_a_buy_a_sale_relies_on_cannot_be_deleted(client, provider):
    buy = trade(client, "buy", "5", "100").json()
    sell = trade(client, "sell", "5", "110", day="2026-12-02").json()
    assert client.delete(f"/market/trades/{buy['id']}").status_code == 422
    assert client.delete(f"/market/trades/{sell['id']}").status_code == 204
    assert client.delete(f"/market/trades/{buy['id']}").status_code == 204
    assert client.get("/market/trades").json() == []


def test_one_currency_per_symbol(client, provider):
    trade(client, "buy", "1", "100")
    assert trade(client, "buy", "1", "100", currency="EUR").status_code == 422


def test_closed_position_keeps_realised_profit(client, provider):
    trade(client, "buy", "2", "100", currency="GBP", symbol="VOD:LSE")
    trade(client, "sell", "2", "110", currency="GBP", symbol="VOD:LSE", day="2026-12-02")
    body = client.get("/market/portfolio").json()
    assert body["holdings"] == []
    assert Decimal(body["realised"]) == 20
    assert Decimal(body["total_value"]) == 0


def test_trades_are_private(client, provider, register_and_login):
    mine = trade(client, "buy", "1", "100").json()
    other = register_and_login("other@example.com")
    assert client.get("/market/trades", headers=other).json() == []
    assert client.delete(f"/market/trades/{mine['id']}", headers=other).status_code == 404


@pytest.mark.parametrize("change", [
    {"quantity": "0"}, {"price": "-1"}, {"side": "short"}, {"currency": "XXX"}, {"symbol": "bad symbol"},
])
def test_invalid_trades(client, provider, change):
    payload = {"symbol": "AAPL", "side": "buy", "quantity": "1", "price": "1", "currency": "USD",
               "trade_date": "2026-12-01", **change}
    assert client.post("/market/trades", json=payload).status_code == 422


# ---------- Twelve Data responses ----------


def twelve_data(monkeypatch, handler):
    monkeypatch.setattr(market_data, "http_client", lambda: httpx.Client(transport=httpx.MockTransport(handler)))
    return market_data.TwelveData("test-key")


def test_twelve_data_quotes(monkeypatch):
    def handler(request):
        assert request.url.params["apikey"] == "test-key"
        assert request.url.params["symbol"] == "AAPL,NOPE"
        return httpx.Response(200, json={
            "AAPL": {"symbol": "AAPL", "name": "Apple Inc", "exchange": "NASDAQ", "currency": "USD",
                     "datetime": "2026-12-07", "open": "1", "high": "2", "low": "0.5", "close": "1.5",
                     "volume": "10", "previous_close": "1.4", "change": "0.1", "percent_change": "7.14",
                     "is_market_open": False},
            "NOPE": {"code": 404, "status": "error", "message": "symbol not found"},
        })

    found = twelve_data(monkeypatch, handler).quotes(["AAPL", "NOPE"])
    assert found["NOPE"] is None
    assert found["AAPL"]["price"] == "1.5"
    assert found["AAPL"]["is_market_open"] is False


def test_twelve_data_rate_limit_is_a_provider_error(monkeypatch):
    provider = twelve_data(monkeypatch, lambda r: httpx.Response(200, json={"code": 429, "status": "error"}))
    with pytest.raises(market_data.ProviderError):
        provider.quotes(["AAPL"])


def test_twelve_data_search_marks_non_us_exchanges(monkeypatch):
    def handler(request):
        return httpx.Response(200, json={"data": [
            {"symbol": "VOD", "instrument_name": "Vodafone", "exchange": "LSE", "country": "United Kingdom",
             "currency": "GBp", "instrument_type": "Common Stock"},
            {"symbol": "VOD", "instrument_name": "Vodafone ADR", "exchange": "NASDAQ",
             "country": "United States", "currency": "USD", "instrument_type": "Depositary Receipt"},
            {"symbol": "VODX", "instrument_name": "Some fund", "exchange": "NYSE", "country": "United States",
             "currency": "USD", "instrument_type": "Mutual Fund"},
        ]})

    found = twelve_data(monkeypatch, handler).search("vod")
    assert [f["symbol"] for f in found] == ["VOD", "VOD:LSE"]


def test_twelve_data_history(monkeypatch):
    def handler(request):
        assert request.url.params["interval"] == "1week"
        return httpx.Response(200, json={"meta": {}, "values": [
            {"datetime": "2026-11-30", "close": "10.5"}, {"datetime": "2026-12-07", "close": "11"},
        ]})

    points = twelve_data(monkeypatch, handler).history("AAPL", "5Y")
    assert points == [{"time": "2026-11-30", "close": "10.5"}, {"time": "2026-12-07", "close": "11"}]


def test_twelve_data_pence_become_pounds(monkeypatch):
    def handler(request):
        return httpx.Response(200, json={"symbol": "VOD", "currency": "GBp", "close": "7050", "change": "-25",
                                         "percent_change": "-0.35", "is_market_open": True})

    found = twelve_data(monkeypatch, handler).quotes(["VOD:LSE"])["VOD:LSE"]
    assert (found["currency"], Decimal(found["price"]), Decimal(found["change"])) == ("GBP", Decimal("70.5"), Decimal("-0.25"))
    assert found["percent_change"] == "-0.35"


# ---------- Finnhub (used when there is no Twelve Data key) ----------


def finnhub(monkeypatch, handler):
    monkeypatch.setattr(market_data, "http_client", lambda: httpx.Client(transport=httpx.MockTransport(handler)))
    return market_data.Finnhub("test-key")


FINNHUB_QUOTE = {"c": 261.74, "d": 2.29, "dp": 0.8826, "h": 263.31, "l": 260.68, "o": 261.07,
                 "pc": 259.45, "t": 1765300000}


def test_finnhub_is_used_without_a_twelve_data_key(monkeypatch):
    monkeypatch.delenv("TWELVE_DATA_API_KEY", raising=False)
    monkeypatch.setenv("FINNHUB_API_KEY", "fh-key")
    provider = market_data.get_provider()
    assert isinstance(provider, market_data.Finnhub) and not market_data.has_charts(provider)
    monkeypatch.setenv("TWELVE_DATA_API_KEY", "td-key")  # Twelve Data wins: it has charts
    assert isinstance(market_data.get_provider(), market_data.TwelveData)
    assert market_data.has_charts(market_data.get_provider())


def test_finnhub_quote_with_profile(monkeypatch):
    def handler(request):
        assert request.headers["X-Finnhub-Token"] == "test-key"
        assert "token" not in request.url.params  # never in the URL
        if request.url.path.endswith("/stock/profile2"):
            return httpx.Response(200, json={"name": "Apple Inc", "exchange": "NASDAQ NMS - GLOBAL MARKET",
                                             "currency": "USD", "marketCapitalization": 3900000.5})
        assert request.url.path.endswith("/quote")
        return httpx.Response(200, json=FINNHUB_QUOTE)

    quote = finnhub(monkeypatch, handler).quotes(["AAPL"])["AAPL"]
    assert (quote["name"], quote["price"], quote["change"], quote["previous_close"]) == (
        "Apple Inc", "261.74", "2.29", "259.45")
    assert Decimal(quote["market_cap"]) == Decimal("3900000500000")
    assert quote["as_of"].startswith("2025-12-09")


def test_finnhub_many_quotes_skip_profiles_and_non_us(monkeypatch):
    paths = []

    def handler(request):
        paths.append(request.url.path)
        if request.url.params["symbol"] == "NOPE":
            return httpx.Response(200, json={"c": 0, "d": None, "dp": None, "h": 0, "l": 0, "o": 0, "pc": 0, "t": 0})
        return httpx.Response(200, json=FINNHUB_QUOTE)

    found = finnhub(monkeypatch, handler).quotes(["AAPL", "NOPE", "VOD:LSE"])
    assert found["AAPL"]["price"] == "261.74" and found["AAPL"]["name"] is None
    assert found["NOPE"] is None and found["VOD:LSE"] is None  # unknown; free plan is US only
    assert all(p.endswith("/quote") for p in paths) and len(paths) == 2


def test_finnhub_search_keeps_us_stocks_and_etfs(monkeypatch):
    def handler(request):
        assert request.url.params["q"] == "apple" and request.url.params["exchange"] == "US"
        return httpx.Response(200, json={"count": 3, "result": [
            {"description": "APPLE INC", "displaySymbol": "AAPL", "symbol": "AAPL", "type": "Common Stock"},
            {"description": "APPLE INC - WARRANT", "displaySymbol": "AAPL.WS", "symbol": "AAPL.WS", "type": "Warrant"},
            {"description": "SPDR S&P 500", "displaySymbol": "SPY", "symbol": "SPY", "type": "ETP"},
        ]})

    found = finnhub(monkeypatch, handler).search("apple")
    assert [(r["symbol"], r["name"]) for r in found] == [("AAPL", "Apple Inc"), ("SPY", "Spdr S&P 500")]


@pytest.mark.parametrize("status_code", [401, 403, 429, 500])
def test_finnhub_failures_are_provider_errors(monkeypatch, status_code):
    provider = finnhub(monkeypatch, lambda r: httpx.Response(status_code, json={"error": "no"}))
    with pytest.raises(market_data.ProviderError):
        provider.quotes(["AAPL"])


def test_with_finnhub_quotes_and_search_work_but_charts_are_off(client, monkeypatch):
    monkeypatch.delenv("TWELVE_DATA_API_KEY", raising=False)
    monkeypatch.setenv("FINNHUB_API_KEY", "fh-key")
    monkeypatch.setattr(market_data, "finnhub_budget", market_data.Budget(per_minute=50, per_day=500))

    def handler(request):
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"result": [
                {"description": "APPLE INC", "symbol": "AAPL", "type": "Common Stock"}]})
        if request.url.path.endswith("/stock/profile2"):
            return httpx.Response(200, json={"name": "Apple Inc", "currency": "USD"})
        return httpx.Response(200, json=FINNHUB_QUOTE)

    monkeypatch.setattr(market_data, "http_client", lambda: httpx.Client(transport=httpx.MockTransport(handler)))
    status = client.get("/market/status").json()
    assert (status["enabled"], status["provider"], status["charts"]) == (True, "Finnhub", False)
    assert client.get("/market/search", params={"q": "apple"}).json()[0]["symbol"] == "AAPL"
    assert client.get("/market/quote/AAPL").json()["price"] == "261.74"
    indices = client.get("/market/indices").json()
    assert all(i["quote"]["price"] == "261.74" for i in indices)
    history = client.get("/market/history/AAPL", params={"range": "1M"})
    assert history.status_code == 503 and "charts" in history.json()["detail"]
    market_data.wait_for_refreshes()
