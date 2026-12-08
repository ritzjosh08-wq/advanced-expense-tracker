"""Bank sync against a fake Plaid (httpx MockTransport): no network, no keys."""

import json
from datetime import date
from decimal import Decimal

import httpx
import pytest
from cryptography.fernet import Fernet

from app import banking
from app.models import BankConnection
from tests.conftest import TestingSessionLocal


def _txn(ident, amount, name, day="2026-12-01", currency="GBP", merchant=None, pending=False):
    return {"transaction_id": ident, "amount": amount, "name": name, "merchant_name": merchant,
            "date": day, "iso_currency_code": currency, "unofficial_currency_code": None,
            "pending": pending}


FIRST_PAGE = [
    _txn("t1", 12.5, "TESCO STORES 2041", merchant="Tesco"),
    _txn("t2", -1500, "SALARY", day="2026-12-02"),  # money in
]
SECOND_PAGE = [
    _txn("t3", 10.99, "NETFLIX.COM", day="2026-12-03"),
    _txn("t4", 18.4, "CAFE DE FLORE PARIS", day="2026-12-04", currency="EUR"),
    _txn("t5", 4.2, "PRET A MANGER", day="2026-12-05", pending=True),  # not posted yet
]
LATER = [_txn("t6", 3.1, "PRET A MANGER", day="2026-12-06")]


class FakePlaid:
    def __init__(self):
        self.requests = []
        self.removed = []
        self.later = []  # transactions that arrive after the first full sync
        self.status = "HISTORICAL_UPDATE_COMPLETE"
        self.fail_with = None  # an error code /transactions/sync answers with once
        self.mutations = 0  # how many times paging hits "data changed, start again"

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if (request.headers.get("PLAID-CLIENT-ID"), request.headers.get("PLAID-SECRET")) != (
            "test-client", "test-secret"
        ):
            return self._error(400, "INVALID_API_KEYS")
        body = json.loads(request.content)
        self.requests.append((request.url.path, body))

        if request.url.path == "/link/token/create":
            return httpx.Response(200, json={"link_token": "link-sandbox-1", "expiration": "x"})
        if request.url.path == "/item/public_token/exchange":
            if body["public_token"] != "public-sandbox-good":
                return self._error(400, "INVALID_PUBLIC_TOKEN")
            return httpx.Response(200, json={"access_token": "access-sandbox-1", "item_id": "item-1"})
        if body.get("access_token") != "access-sandbox-1":
            return self._error(400, "INVALID_ACCESS_TOKEN")
        if request.url.path == "/item/remove":
            self.removed.append(body["access_token"])
            return httpx.Response(200, json={"request_id": "r"})
        if request.url.path == "/transactions/sync":
            return self._sync(body.get("cursor"))
        return httpx.Response(404)

    def _sync(self, cursor):
        if self.fail_with:
            code, self.fail_with = self.fail_with, None
            return self._error(400, code)
        if cursor is None:
            return self._page(FIRST_PAGE, "c1", has_more=True)
        if cursor == "c1":
            if self.mutations:
                self.mutations -= 1
                return self._error(400, "TRANSACTIONS_SYNC_MUTATION_DURING_PAGINATION")
            return self._page(SECOND_PAGE, "c2")
        if cursor == "c2":
            later, self.later = self.later, []
            return self._page(later, "c3" if later else "c2")
        return self._page([], cursor)

    def _page(self, added, next_cursor, has_more=False):
        return httpx.Response(200, json={
            "added": added, "modified": [], "removed": [], "next_cursor": next_cursor,
            "has_more": has_more, "transactions_update_status": self.status,
        })

    @staticmethod
    def _error(status, code):
        return httpx.Response(status, json={"error_type": "X", "error_code": code,
                                            "error_message": code, "display_message": None})


@pytest.fixture
def plaid(monkeypatch):
    monkeypatch.setenv("PLAID_CLIENT_ID", "test-client")
    monkeypatch.setenv("PLAID_SECRET", "test-secret")
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", Fernet.generate_key().decode())
    monkeypatch.delenv("PLAID_ENV", raising=False)
    monkeypatch.delenv("PLAID_COUNTRY_CODES", raising=False)
    fake = FakePlaid()
    monkeypatch.setattr(banking, "http_client", lambda: httpx.Client(transport=httpx.MockTransport(fake)))
    return fake


def _connect(client, institution="Royal Bank of Plaid") -> dict:
    response = client.post("/banking/link", json={"public_token": "public-sandbox-good",
                                                  "institution": institution})
    assert response.status_code == 201, response.text
    return response.json()


def test_switched_off_without_keys(client, monkeypatch):
    for name in ("PLAID_CLIENT_ID", "PLAID_SECRET", "TOKEN_ENCRYPTION_KEY"):
        monkeypatch.delenv(name, raising=False)

    assert client.get("/banking/status").json()["enabled"] is False
    assert client.post("/banking/connect").status_code == 503
    assert client.post("/banking/sync").status_code == 503


def test_link_token_is_for_this_user_and_uk_banks(client, plaid):
    response = client.post("/banking/connect")

    assert response.json() == {"link_token": "link-sandbox-1"}
    path, body = plaid.requests[0]
    me = client.get("/auth/me").json()
    assert path == "/link/token/create"
    assert body["user"] == {"client_user_id": str(me["id"])}  # an id, no personal details
    assert body["country_codes"] == ["GB"]
    assert body["products"] == ["transactions"]


def test_connect_stores_the_token_encrypted(client, plaid):
    connection = _connect(client)

    assert connection["provider"] == "Royal Bank of Plaid"
    with TestingSessionLocal() as db:
        stored = db.get(BankConnection, connection["id"])
        assert "access-sandbox-1" not in stored.access_token
        assert banking.decrypt(stored.access_token) == "access-sandbox-1"
        assert stored.item_id == "item-1"
    assert client.get("/banking/status").json()["connections"][0]["provider"] == "Royal Bank of Plaid"


def test_a_bad_public_token_is_reported(client, plaid):
    response = client.post("/banking/link", json={"public_token": "made-up"})

    assert response.status_code == 400
    assert "didn't go through" in response.json()["detail"]
    assert client.get("/banking/status").json()["connections"] == []


def test_sync_imports_posted_spending_only(client, plaid):
    _connect(client)

    data = client.post("/banking/sync").json()

    assert data["imported"] == 3  # not the salary (money in) or the pending coffee
    assert data["still_loading"] is False
    expenses = {e["note"]: e for e in client.get("/expenses").json()}
    assert set(expenses) == {"Tesco", "NETFLIX.COM", "CAFE DE FLORE PARIS"}
    assert expenses["Tesco"]["category"]["name"] == "Food"
    assert expenses["NETFLIX.COM"]["category"]["name"] == "Entertainment"
    cafe = expenses["CAFE DE FLORE PARIS"]
    assert (cafe["currency"], Decimal(cafe["original_amount"])) == ("EUR", Decimal("18.40"))
    assert Decimal(cafe["amount"]) == Decimal("15.64")  # 18.40 EUR at the test rate 0.85
    assert Decimal(data["total"]) == Decimal("12.50") + Decimal("10.99") + Decimal("15.64")
    with TestingSessionLocal() as db:
        assert db.query(BankConnection).one().sync_cursor == "c2"


def test_next_sync_carries_on_from_the_cursor(client, plaid):
    _connect(client)
    client.post("/banking/sync")
    plaid.later = LATER

    again = client.post("/banking/sync").json()

    assert again["imported"] == 1
    assert plaid.requests[-1][1]["cursor"] == "c2"
    assert len(client.get("/expenses").json()) == 4


def test_sync_skips_rows_already_uploaded_from_a_statement(client, make_expense, plaid):
    make_expense(amount=12.50, note="Tesco", expense_date="2026-12-01")
    _connect(client)

    data = client.post("/banking/sync").json()

    assert data["imported"] == 2 and data["skipped_duplicates"] == 1


def test_paging_restarts_when_the_bank_data_changes(client, plaid):
    plaid.mutations = 1
    _connect(client)

    data = client.post("/banking/sync").json()

    assert data["imported"] == 3  # nothing lost or doubled by the restart


def test_history_still_loading_is_reported(client, plaid):
    plaid.status = "NOT_READY"
    _connect(client)

    assert client.post("/banking/sync").json()["still_loading"] is True


def test_bank_needing_a_new_sign_in_is_explained(client, plaid):
    _connect(client)
    plaid.fail_with = "ITEM_LOGIN_REQUIRED"

    response = client.post("/banking/sync")

    assert response.status_code == 400
    assert "sign in again" in response.json()["detail"]
    with TestingSessionLocal() as db:
        assert db.query(BankConnection).one().sync_cursor is None  # nothing half-saved


def test_sync_needs_a_connection(client, plaid):
    response = client.post("/banking/sync")

    assert response.status_code == 400
    assert "Connect a bank" in response.json()["detail"]


def test_disconnect_only_your_own(anon_client, register_and_login, plaid):
    me = register_and_login("me@example.com")
    other = register_and_login("other@example.com")
    anon_client.headers.update(me)
    connection = _connect(anon_client)
    anon_client.post("/banking/sync")

    assert anon_client.delete(f"/banking/connections/{connection['id']}", headers=other).status_code == 404
    assert anon_client.delete(f"/banking/connections/{connection['id']}").status_code == 204
    assert plaid.removed == ["access-sandbox-1"]  # Plaid is told too
    assert anon_client.get("/banking/status").json()["connections"] == []
    assert len(anon_client.get("/expenses").json()) == 3  # synced expenses are kept


def test_a_malformed_encryption_key_is_explained(client, plaid, monkeypatch):
    monkeypatch.setenv("TOKEN_ENCRYPTION_KEY", "my-secret-key")

    response = client.post("/banking/link", json={"public_token": "public-sandbox-good"})

    assert response.status_code == 400
    assert "TOKEN_ENCRYPTION_KEY" in response.json()["detail"]


def test_spending_rows_validate_amounts():
    rows = banking.spending_rows([
        _txn("a", 1200, "Ramen", currency="JPY"),
        _txn("b", 12.5, "Bad yen", currency="JPY"),
        _txn("c", 5, "Unknown money", currency="XYZ"),
        _txn("d", 5, "Broken", day="not a date"),
        {**_txn("e", 5, "Crypto"), "iso_currency_code": None, "unofficial_currency_code": "BTC"},
    ])

    assert [(r["note"], r["amount"], r["external_id"], r["expense_date"]) for r in rows] == [
        ("Ramen", Decimal("1200"), "plaid:a", date(2026, 12, 1))
    ]
