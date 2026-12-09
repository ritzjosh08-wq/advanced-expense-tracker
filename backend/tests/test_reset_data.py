"""TEMPORARY testing feature: DELETE /auth/me/data wipes the user's data but keeps the account."""

from datetime import date

from app.models import BankConnection, CategoryIcon, Trade, User, WatchlistItem
from tests.conftest import TestingSessionLocal


def test_reset_is_off_by_default(client, make_expense, monkeypatch):
    monkeypatch.delenv("ALLOW_DATA_RESET", raising=False)
    make_expense()

    assert client.delete("/auth/me/data").status_code == 404
    assert len(client.get("/expenses").json()) == 1


def test_reset_is_off_unless_exactly_true(client, monkeypatch):
    monkeypatch.setenv("ALLOW_DATA_RESET", "1")
    assert client.delete("/auth/me/data").status_code == 404


def test_reset_needs_sign_in(anon_client, monkeypatch):
    monkeypatch.setenv("ALLOW_DATA_RESET", "true")
    assert anon_client.delete("/auth/me/data").status_code == 401


def test_reset_deletes_only_my_data(client, make_expense, register_and_login, monkeypatch):
    monkeypatch.setenv("ALLOW_DATA_RESET", "true")
    make_expense(note="mine", category="Food")
    assert client.put("/budgets", json={"category": "Food", "amount": 100}).status_code == 200
    client.put("/categories/Food/icon", json={"icon": "🍜"})
    with TestingSessionLocal() as db:
        me = db.query(User).filter_by(email="test@example.com").one()
        db.add_all([
            Trade(user_id=me.id, symbol="AAPL", side="buy", quantity=1, price=100, currency="USD",
                  trade_date=date(2026, 12, 1)),
            WatchlistItem(user_id=me.id, symbol="MSFT"),
            BankConnection(user_id=me.id, provider="Test Bank", item_id="item-1", access_token="encrypted"),
        ])
        db.commit()
        version = me.data_version
    other = register_and_login("other@example.com", "password456")
    client.post("/expenses", json={"amount": 5, "category": "Food", "expense_date": "2026-12-01"},
                headers=other)
    client.get("/dashboard")  # fill the results cache, which the reset must invalidate

    response = client.delete("/auth/me/data")

    assert response.status_code == 200
    assert client.get("/expenses").json() == []
    assert client.get("/budgets").json() == []
    assert client.get("/categories/icons").json() == {}
    assert client.get("/dashboard").json()["expenses"] == []
    assert client.get("/auth/me").status_code == 200
    with TestingSessionLocal() as db:
        me = db.query(User).filter_by(email="test@example.com").one()
        assert me.data_version > version
        for model in (Trade, WatchlistItem, BankConnection, CategoryIcon):
            assert db.query(model).filter_by(user_id=me.id).count() == 0
    assert len(client.get("/expenses", headers=other).json()) == 1
