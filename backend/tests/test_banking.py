"""Open Banking sync against a fake TrueLayer (httpx MockTransport): no network, no keys."""

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from cryptography.fernet import Fernet

from app import banking
from app.models import BankConnection
from tests.conftest import TestingSessionLocal

ACCOUNT_TRANSACTIONS = [
    {"transaction_id": "t1", "normalised_provider_transaction_id": "n1",
     "timestamp": "2026-12-01T00:00:00", "description": "TESCO STORES 2041", "merchant_name": "Tesco",
     "amount": -12.5, "currency": "GBP", "transaction_type": "DEBIT"},
    {"transaction_id": "t2", "normalised_provider_transaction_id": "n2",
     "timestamp": "2026-12-02T00:00:00", "description": "SALARY", "amount": 1500,
     "currency": "GBP", "transaction_type": "CREDIT"},
    {"transaction_id": "t3", "timestamp": "2026-12-03T00:00:00", "description": "NETFLIX.COM",
     "amount": -10.99, "currency": "GBP", "transaction_type": "DEBIT"},
]
CARD_TRANSACTIONS = [
    {"transaction_id": "c1", "normalised_provider_transaction_id": "nc1",
     "timestamp": "2026-12-04T10:00:00+00:00", "description": "CAFE DE FLORE PARIS",
     "amount": 18.4, "currency": "EUR", "transaction_type": "DEBIT"},
]


class FakeTrueLayer:
    def __init__(self):
        self.access_token = "access-1"
        self.token_requests = []
        self.transaction_queries = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/connect/token":
            body = json.loads(request.content)
            self.token_requests.append(body)
            if body["client_secret"] != "test-secret":
                return httpx.Response(401)
            if body["grant_type"] == "authorization_code" and body["code"] == "good-code":
                return httpx.Response(200, json={"access_token": "access-1", "expires_in": 3600,
                                                 "refresh_token": "refresh-1", "token_type": "Bearer"})
            if body["grant_type"] == "refresh_token" and body["refresh_token"] == "refresh-1":
                self.access_token = "access-2"
                return httpx.Response(200, json={"access_token": "access-2", "expires_in": 3600,
                                                 "token_type": "Bearer"})
            return httpx.Response(400, json={"error": "invalid_grant"})

        if request.headers.get("Authorization") != f"Bearer {self.access_token}":
            return httpx.Response(401)
        path = request.url.path.removeprefix("/data/v1")
        if path.endswith("/transactions"):
            self.transaction_queries.append(dict(request.url.params))
        results = {
            "/me": [{"provider": {"display_name": "Mock Bank"}}],
            "/accounts": [{"account_id": "acc1"}],
            "/cards": [{"account_id": "card1"}],
            "/accounts/acc1/transactions": ACCOUNT_TRANSACTIONS,
            "/cards/card1/transactions": CARD_TRANSACTIONS,
        }.get(path)
        if results is None:
            return httpx.Response(404)
        return httpx.Response(200, json={"results": results, "status": "Succeeded"})


@pytest.fixture
def truelayer(monkeypatch):
    monkeypatch.setenv("TRUELAYER_CLIENT_ID", "test-client")
    monkeypatch.setenv("TRUELAYER_CLIENT_SECRET", "test-secret")
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.delenv("TRUELAYER_ENV", raising=False)
    fake = FakeTrueLayer()
    monkeypatch.setattr(banking, "http_client", lambda: httpx.Client(transport=httpx.MockTransport(fake)))
    return fake


def _state(client) -> str:
    url = client.post("/banking/connect").json()["url"]
    return parse_qs(urlparse(url).query)["state"][0]


def _connect(client) -> dict:
    response = client.post("/banking/callback", json={"code": "good-code", "state": _state(client)})
    assert response.status_code == 201, response.text
    return response.json()


def test_switched_off_without_keys(client, monkeypatch):
    for name in ("TRUELAYER_CLIENT_ID", "TRUELAYER_CLIENT_SECRET", "TOKEN_ENCRYPTION_KEY"):
        monkeypatch.delenv(name, raising=False)

    assert client.get("/banking/status").json()["enabled"] is False
    assert client.post("/banking/connect").status_code == 503
    assert client.post("/banking/sync").status_code == 503


def test_auth_link_points_at_the_sandbox_mock_bank(client, truelayer):
    url = urlparse(client.post("/banking/connect").json()["url"])
    query = parse_qs(url.query)

    assert url.netloc == "auth.truelayer-sandbox.com"
    assert query["client_id"] == ["test-client"]
    assert query["providers"] == ["uk-cs-mock"]
    assert query["redirect_uri"] == ["http://localhost:5173/bank/callback"]
    assert "transactions" in query["scope"][0] and "offline_access" in query["scope"][0]


def test_connect_stores_tokens_encrypted(client, truelayer):
    connection = _connect(client)

    assert connection["provider"] == "Mock Bank"
    with TestingSessionLocal() as db:
        stored = db.get(BankConnection, connection["id"])
        assert "access-1" not in stored.access_token
        assert banking.decrypt(stored.access_token) == "access-1"
        assert banking.decrypt(stored.refresh_token) == "refresh-1"
    assert client.get("/banking/status").json()["connections"][0]["provider"] == "Mock Bank"


def test_callback_rejects_a_bad_or_foreign_state(anon_client, register_and_login, truelayer):
    me = register_and_login("me@example.com")
    other = register_and_login("other@example.com")
    others_state = parse_qs(urlparse(
        anon_client.post("/banking/connect", headers=other).json()["url"]).query)["state"][0]

    forged = anon_client.post("/banking/callback", headers=me, json={"code": "good-code", "state": "x"})
    foreign = anon_client.post("/banking/callback", headers=me,
                               json={"code": "good-code", "state": others_state})

    assert forged.status_code == 400
    assert foreign.status_code == 400 and "different account" in foreign.json()["detail"]
    assert truelayer.token_requests == []  # nothing was exchanged


def test_bad_code_is_reported(client, truelayer):
    response = client.post("/banking/callback", json={"code": "wrong", "state": _state(client)})

    assert response.status_code == 400
    assert "didn't accept" in response.json()["detail"]


def test_sync_imports_spending_and_skips_income(client, truelayer):
    _connect(client)

    data = client.post("/banking/sync").json()

    assert data["imported"] == 3
    assert data["skipped_duplicates"] == 0
    expenses = {e["note"]: e for e in client.get("/expenses").json()}
    assert set(expenses) == {"Tesco", "NETFLIX.COM", "CAFE DE FLORE PARIS"}
    assert expenses["Tesco"]["category"]["name"] == "Food"
    assert expenses["NETFLIX.COM"]["category"]["name"] == "Entertainment"
    cafe = expenses["CAFE DE FLORE PARIS"]
    assert (cafe["currency"], Decimal(cafe["original_amount"])) == ("EUR", Decimal("18.40"))
    assert Decimal(cafe["amount"]) == Decimal("15.64")  # 18.40 EUR at the test rate 0.85
    assert Decimal(data["total"]) == Decimal("12.50") + Decimal("10.99") + Decimal("15.64")
    assert {s["category"] for s in data["summary"]} >= {"Food", "Entertainment"}
    assert truelayer.transaction_queries[0]["to"] == datetime.now(UTC).date().isoformat()


def test_second_sync_skips_what_is_already_saved(client, truelayer):
    _connect(client)
    client.post("/banking/sync")

    again = client.post("/banking/sync").json()

    assert again["imported"] == 0
    assert again["skipped_duplicates"] == 3
    assert len(client.get("/expenses").json()) == 3


def test_sync_skips_rows_already_uploaded_from_a_statement(client, make_expense, truelayer):
    make_expense(amount=12.50, note="Tesco", expense_date="2026-12-01")
    _connect(client)

    data = client.post("/banking/sync").json()

    assert data["imported"] == 2 and data["skipped_duplicates"] == 1


def test_expired_token_is_refreshed(client, truelayer):
    connection = _connect(client)
    with TestingSessionLocal() as db:
        db.get(BankConnection, connection["id"]).expires_at = datetime.now(UTC) - timedelta(minutes=5)
        db.commit()

    assert client.post("/banking/sync").json()["imported"] == 3

    assert truelayer.token_requests[-1]["grant_type"] == "refresh_token"
    with TestingSessionLocal() as db:
        assert banking.decrypt(db.get(BankConnection, connection["id"]).access_token) == "access-2"


def test_sync_needs_a_connection(client, truelayer):
    response = client.post("/banking/sync")

    assert response.status_code == 400
    assert "Connect a bank" in response.json()["detail"]


def test_disconnect_only_your_own(anon_client, register_and_login, truelayer):
    me = register_and_login("me@example.com")
    other = register_and_login("other@example.com")
    anon_client.headers.update(me)
    connection = _connect(anon_client)
    anon_client.post("/banking/sync")

    assert anon_client.delete(f"/banking/connections/{connection['id']}", headers=other).status_code == 404
    assert anon_client.delete(f"/banking/connections/{connection['id']}").status_code == 204
    assert anon_client.get("/banking/status").json()["connections"] == []
    assert len(anon_client.get("/expenses").json()) == 3  # synced expenses are kept


def test_spending_rows_validate_amounts():
    rows = banking.spending_rows([
        {"transaction_id": "a", "timestamp": "2026-12-01", "description": "Ramen",
         "amount": -1200, "currency": "JPY", "transaction_type": "DEBIT"},
        {"transaction_id": "b", "timestamp": "2026-12-01", "description": "Bad yen",
         "amount": -12.5, "currency": "JPY", "transaction_type": "DEBIT"},
        {"transaction_id": "c", "timestamp": "2026-12-01", "description": "Unknown money",
         "amount": -5, "currency": "XYZ", "transaction_type": "DEBIT"},
        {"transaction_id": "d", "timestamp": "not a date", "description": "Broken",
         "amount": -5, "currency": "GBP", "transaction_type": "DEBIT"},
    ])

    assert [(r["note"], r["amount"], r["external_id"]) for r in rows] == [
        ("Ramen", Decimal("1200"), "truelayer:a")
    ]
