from datetime import date
from decimal import Decimal

THIS_MONTH = date.today().strftime("%Y-%m")
TODAY = date.today().isoformat()


def test_set_and_list_budgets(client):
    response = client.put("/budgets", json={"category": "food", "amount": 200})

    assert response.status_code == 200
    assert response.json()["category"]["name"] == "Food"
    assert response.json()["amount"] == "200.00"
    assert [b["category"]["name"] for b in client.get("/budgets").json()] == ["Food"]


def test_setting_a_budget_again_updates_it(client):
    first = client.put("/budgets", json={"category": "Food", "amount": 200}).json()
    second = client.put("/budgets", json={"category": "food", "amount": 250}).json()

    assert first["id"] == second["id"]
    assert len(client.get("/budgets").json()) == 1
    assert second["amount"] == "250.00"


def test_budget_rejects_invalid_amount(client):
    assert client.put("/budgets", json={"category": "Food", "amount": 0}).status_code == 422


def test_delete_budget(client):
    budget = client.put("/budgets", json={"category": "Food", "amount": 200}).json()

    assert client.delete(f"/budgets/{budget['id']}").status_code == 204
    assert client.get("/budgets").json() == []
    assert client.delete(f"/budgets/{budget['id']}").status_code == 404


def test_budget_status_flags_over_and_warning(client, make_expense):
    client.put("/budgets", json={"category": "Food", "amount": 100})
    client.put("/budgets", json={"category": "Travel", "amount": 100})
    client.put("/budgets", json={"category": "Shopping", "amount": 100})
    make_expense(amount=120, category="Food", expense_date=TODAY)
    make_expense(amount=85, category="Travel", expense_date=TODAY)
    make_expense(amount=10, category="Shopping", expense_date=TODAY)

    report = client.get("/budgets/status").json()

    assert report["month"] == THIS_MONTH
    rows = {row["category"]: row for row in report["budgets"]}
    assert [row["category"] for row in report["budgets"]] == ["Food", "Travel", "Shopping"]
    assert rows["Food"]["status"] == "over"
    assert Decimal(rows["Food"]["remaining"]) == Decimal("-20")
    assert rows["Travel"]["status"] == "warning"
    assert rows["Shopping"]["status"] == "ok"
    assert rows["Shopping"]["percentage"] == 10.0


def test_budget_status_only_counts_that_month(client, make_expense):
    client.put("/budgets", json={"category": "Food", "amount": 100})
    make_expense(amount=500, category="Food", expense_date="2026-01-15")

    report = client.get("/budgets/status", params={"month": "2026-02"}).json()

    assert Decimal(report["budgets"][0]["spent"]) == 0
    assert client.get("/budgets/status", params={"month": "2026-13"}).status_code == 422


def test_budgets_are_per_user(client, register_and_login):
    client.put("/budgets", json={"category": "Food", "amount": 100})
    other_user = register_and_login("other@example.com", "password456")
    budget_id = client.get("/budgets").json()[0]["id"]

    assert client.get("/budgets", headers=other_user).json() == []
    assert client.delete(f"/budgets/{budget_id}", headers=other_user).status_code == 404
