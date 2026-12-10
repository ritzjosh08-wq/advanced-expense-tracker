"""GET /dashboard, the per-user results cache, gzip and the Server-Timing header."""

from decimal import Decimal

import pytest

from app import results
from app.analytics import anomalies as anomaly_model
from app.models import User
from tests.conftest import TestingSessionLocal

KEYS = {"expenses", "summary", "by_category", "all_time_by_category", "monthly", "categories",
        "budget_report", "alerts_report", "forecast", "savings"}


def data_version(email="test@example.com") -> int:
    with TestingSessionLocal() as db:
        return db.query(User).filter_by(email=email).one().data_version


def test_dashboard_matches_the_single_endpoints(client, make_expense):
    make_expense(amount=10, category="food", expense_date="2026-11-03")
    make_expense(amount=25, category="travel", expense_date="2026-12-01")
    client.put("/budgets", json={"category": "food", "amount": 100})

    body = client.get("/dashboard").json()
    assert set(body) == KEYS
    assert body["expenses"] == client.get("/expenses").json()
    assert body["summary"] == client.get("/stats/summary").json()
    assert body["by_category"] == client.get("/stats/by-category").json()
    assert body["monthly"] == client.get("/stats/monthly").json()
    assert body["forecast"] == client.get("/ml/forecast").json()
    assert body["savings"] == client.get("/ml/savings").json()
    assert body["budget_report"] == client.get("/budgets/status").json()
    assert body["alerts_report"] == body["budget_report"]


def test_dashboard_filters_and_budget_month(client, make_expense):
    make_expense(amount=10, category="food", expense_date="2026-11-03")
    make_expense(amount=25, category="travel", expense_date="2026-12-01")

    body = client.get("/dashboard", params={"category": "Travel", "month": "2026-11"}).json()
    assert [e["category"]["name"] for e in body["expenses"]] == ["Travel"]
    assert Decimal(body["summary"]["total"]) == 25
    assert {c["category"] for c in body["all_time_by_category"]} == {"Food", "Travel"}
    assert body["budget_report"]["month"] == "2026-11"
    assert body["alerts_report"]["month"] != "2026-11"

    assert client.get("/dashboard", params={"month": "2026-13"}).status_code == 422
    assert client.get("/dashboard", params={"start_date": "2026-12-02", "end_date": "2026-12-01"}).status_code == 422


def test_dashboard_needs_sign_in(anon_client):
    assert anon_client.get("/dashboard").status_code == 401


def test_anomalies_are_computed_once_until_the_data_changes(client, make_expense, monkeypatch):
    calls = []
    real_find = anomaly_model.find
    monkeypatch.setattr(anomaly_model, "find", lambda items, **kw: calls.append(1) or real_find(items, **kw))
    make_expense(amount=10)

    client.get("/ml/anomalies", params={"limit": 5})
    client.get("/ml/anomalies", params={"limit": 50})
    assert len(calls) == 1

    make_expense(amount=900)
    client.get("/ml/anomalies")
    assert len(calls) == 2


@pytest.mark.parametrize("change", ["create", "update", "delete", "budget", "income", "currency", "import"])
def test_every_change_refreshes_cached_results(client, make_expense, change):
    expense = make_expense(amount=10, category="food")
    before = client.get("/dashboard").json()
    version = data_version()

    if change == "create":
        make_expense(amount=5)
    elif change == "update":
        client.patch(f"/expenses/{expense['id']}", json={"category": "travel"})
    elif change == "delete":
        client.delete(f"/expenses/{expense['id']}")
    elif change == "budget":
        client.put("/budgets", json={"category": "food", "amount": 50})
    elif change == "income":
        client.patch("/auth/me", json={"monthly_income": 2000})
    elif change == "currency":
        client.patch("/auth/me", json={"base_currency": "EUR"})
    elif change == "import":
        csv = b"date,amount,description\n2026-12-02,7.50,Cafe\n"
        client.post("/expenses/import", files={"file": ("s.csv", csv, "text/csv")})

    assert data_version() > version
    assert client.get("/dashboard").json() != before


def test_reading_does_not_change_the_version(client, make_expense):
    make_expense()
    version = data_version()
    client.get("/dashboard")
    client.get("/ml/persona")
    client.patch("/auth/me", json={"title": "Dr"})  # not used by any cached result
    assert data_version() == version


def test_cached_results_are_per_user(client, make_expense, register_and_login):
    make_expense(amount=10)
    client.get("/dashboard")
    other = register_and_login("other@example.com")
    body = client.get("/dashboard", headers=other).json()
    assert body["expenses"] == []
    assert Decimal(body["summary"]["total"]) == 0


def test_cache_stays_within_its_size():
    cache = results.results.__class__(max_entries=2)

    class FakeUser:
        id, data_version = 1, 0

    for n in range(5):
        cache.get(FakeUser, "x", n, lambda n=n: n)
    assert len(cache._entries) == 2


def test_large_responses_are_gzipped_and_timed(client, make_expense):
    for n in range(30):
        make_expense(amount=n + 1, note=f"Shop number {n}")
    response = client.get("/expenses", headers={"Accept-Encoding": "gzip"})
    assert response.headers["content-encoding"] == "gzip"
    timing = response.headers["server-timing"]
    assert "db;dur=" in timing and "queries" in timing and "total;dur=" in timing
