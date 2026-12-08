from datetime import date

import pytest


def test_health_check(client):
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_expense(make_expense):
    expense = make_expense(amount=4.75, category="  coffee ", note="Costa")

    assert expense["id"] > 0
    assert expense["amount"] == "4.75"
    assert expense["note"] == "Costa"
    assert expense["category"]["name"] == "Coffee"


def test_create_expense_defaults_to_today(client):
    response = client.post("/expenses", json={"amount": 3.40, "category": "Travel"})

    assert response.status_code == 201
    assert response.json()["expense_date"] == date.today().isoformat()


@pytest.mark.parametrize(
    "payload",
    [
        {"amount": -5, "category": "Food"},
        {"amount": 0, "category": "Food"},
        {"amount": "abc", "category": "Food"},
        {"amount": 10, "category": ""},
        {"category": "Food"},
        {"amount": 10},
    ],
)
def test_create_expense_rejects_invalid_data(client, payload):
    response = client.post("/expenses", json=payload)

    assert response.status_code == 422


def test_list_expenses_newest_first(client, make_expense):
    make_expense(note="older", expense_date="2026-11-01")
    make_expense(note="newer", expense_date="2026-12-05")

    notes = [expense["note"] for expense in client.get("/expenses").json()]

    assert notes == ["newer", "older"]


def test_filter_by_category(client, make_expense):
    make_expense(category="Food")
    make_expense(category="Travel")

    response = client.get("/expenses", params={"category": "food"})

    assert [e["category"]["name"] for e in response.json()] == ["Food"]


def test_filter_by_date_range(client, make_expense):
    make_expense(note="november", expense_date="2026-11-15")
    make_expense(note="december", expense_date="2026-12-15")

    response = client.get(
        "/expenses", params={"start_date": "2026-12-01", "end_date": "2026-12-31"}
    )

    assert [e["note"] for e in response.json()] == ["december"]


def test_get_expense(client, make_expense):
    created = make_expense()

    response = client.get(f"/expenses/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_update_expense_changes_only_sent_fields(client, make_expense):
    created = make_expense(amount=12.50, note="Tesco")

    response = client.patch(f"/expenses/{created['id']}", json={"amount": 5.20})

    assert response.status_code == 200
    assert response.json()["amount"] == "5.20"
    assert response.json()["note"] == "Tesco"


def test_update_expense_category(client, make_expense):
    created = make_expense(category="Food")

    response = client.patch(f"/expenses/{created['id']}", json={"category": "drinks"})

    assert response.json()["category"]["name"] == "Drinks"


def test_delete_expense(client, make_expense):
    created = make_expense()

    delete_response = client.delete(f"/expenses/{created['id']}")
    get_response = client.get(f"/expenses/{created['id']}")

    assert delete_response.status_code == 204
    assert get_response.status_code == 404


@pytest.mark.parametrize(
    ("method", "body"),
    [("get", None), ("patch", {"amount": 1}), ("delete", None)],
)
def test_missing_expense_returns_404(client, method, body):
    response = client.request(method, "/expenses/9999", json=body)

    assert response.status_code == 404
    assert response.json() == {"detail": "Expense not found"}

def test_update_expense_can_clear_note(client, make_expense):
    created = make_expense(note="Tesco")

    response = client.patch(f"/expenses/{created['id']}", json={"note": None})

    assert response.status_code == 200
    assert response.json()["note"] is None
    assert response.json()["amount"] == created["amount"]


def test_update_expense_ignores_null_required_fields(client, make_expense):
    created = make_expense(amount=12.50, category="Food")

    response = client.patch(
        f"/expenses/{created['id']}", json={"amount": None, "category": None}
    )

    assert response.status_code == 200
    assert response.json()["amount"] == "12.50"
    assert response.json()["category"]["name"] == "Food"


def test_invalid_date_range_is_rejected(client):
    response = client.get(
        "/expenses", params={"start_date": "2026-12-31", "end_date": "2026-12-01"}
    )

    assert response.status_code == 422


def test_export_csv(client, make_expense):
    make_expense(amount=12.50, category="Food", note="Tesco", expense_date="2026-11-01")
    make_expense(amount=3.20, category="Coffee", note=None, expense_date="2026-12-02")

    response = client.get("/expenses/export")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "attachment" in response.headers["content-disposition"]
    lines = response.text.strip().splitlines()
    assert lines == [
        "date,category,amount,note,original_amount,original_currency",
        "2026-12-02,Coffee,3.20,,3.20,GBP",
        "2026-11-01,Food,12.50,Tesco,12.50,GBP",
    ]


def test_export_csv_respects_filters(client, make_expense):
    make_expense(category="Food")
    make_expense(category="Travel")

    response = client.get("/expenses/export", params={"category": "travel"})

    lines = response.text.strip().splitlines()
    assert len(lines) == 2
    assert ",Travel," in lines[1]


def test_export_needs_login(anon_client):
    assert anon_client.get("/expenses/export").status_code == 401
