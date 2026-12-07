from decimal import Decimal


def test_summary_with_no_expenses(client):
    data = client.get("/stats/summary").json()

    assert Decimal(data["total"]) == 0
    assert data["count"] == 0
    assert Decimal(data["average"]) == 0


def test_summary(client, make_expense):
    make_expense(amount=10)
    make_expense(amount=20)
    make_expense(amount=30)

    data = client.get("/stats/summary").json()

    assert Decimal(data["total"]) == Decimal("60")
    assert data["count"] == 3
    assert Decimal(data["average"]) == Decimal("20")


def test_totals_by_category(client, make_expense):
    make_expense(amount=650, category="Rent")
    make_expense(amount=12.50, category="Food")
    make_expense(amount=8.99, category="Food")
    make_expense(amount=4.75, category="Coffee")

    data = client.get("/stats/by-category").json()

    assert [row["category"] for row in data] == ["Rent", "Food", "Coffee"]
    assert data[1]["count"] == 2
    assert Decimal(data[1]["total"]) == Decimal("21.49")
    assert [row["percentage"] for row in data] == [96.1, 3.2, 0.7]


def test_monthly_totals(client, make_expense):
    make_expense(amount=100, expense_date="2026-11-03")
    make_expense(amount=50, expense_date="2026-11-20")
    make_expense(amount=25, expense_date="2026-12-01")

    data = client.get("/stats/monthly").json()

    assert [row["month"] for row in data] == ["2026-11", "2026-12"]
    assert Decimal(data[0]["total"]) == Decimal("150")
    assert data[0]["count"] == 2