from datetime import date
from decimal import Decimal

from app import ml

TODAY = date(2026, 12, 7)
FORECAST = {"month": "2027-01", "predicted": Decimal("900"), "based_on_months": 6}


def months(*values, start="2026-06"):
    return {ml.add_months(start, i): Decimal(v) for i, v in enumerate(values)}


def test_can_save_is_income_minus_forecast():
    plan = ml.savings_plan({}, FORECAST, Decimal("1500"), TODAY)

    assert plan["can_save"] == Decimal("600.00")
    assert plan["target"] == Decimal("600.00")
    assert plan["savings_rate"] == 40.0
    assert "£600.00 left over" in plan["message"]


def test_recent_overspending_is_an_opportunity():
    # Usually £100 on Food; the last two months averaged £160.
    category_months = {"Food": months(100, 100, 100, 100, 150, 170)}

    plan = ml.savings_plan(category_months, FORECAST, Decimal("1500"), TODAY)

    [opportunity] = plan["opportunities"]
    assert opportunity["category"] == "Food"
    assert opportunity["typical"] == Decimal("100.00")
    assert opportunity["recent"] == Decimal("160.00")
    assert opportunity["saving"] == Decimal("60.00")
    assert plan["target"] == Decimal("660.00")


def test_discretionary_spending_gets_a_ten_percent_trim():
    plan = ml.savings_plan({"Entertainment": months(40, 40, 40, 40, 40, 40)}, FORECAST, None, TODAY)

    assert plan["opportunities"][0]["saving"] == Decimal("4.00")
    assert plan["opportunities"][0]["suggested_limit"] == Decimal("36.00")


def test_essentials_are_never_suggested():
    plan = ml.savings_plan({"Rent": months(650, 650, 650, 650, 700, 900)}, FORECAST, None, TODAY)

    assert plan["opportunities"] == []


def test_without_income_there_is_no_total():
    plan = ml.savings_plan({}, FORECAST, None, TODAY)

    assert plan["can_save"] is None
    assert "Enter your monthly income" in plan["message"]


def test_overspending_message_when_income_is_too_low():
    plan = ml.savings_plan({}, FORECAST, Decimal("800"), TODAY)

    assert plan["can_save"] == Decimal("-100.00")
    assert "£100.00 more than you earn" in plan["message"]


def test_no_history_means_no_plan():
    plan = ml.savings_plan({}, {"month": "2027-01", "predicted": None}, Decimal("1000"), TODAY)

    assert plan["can_save"] is None
    assert "full month of expenses" in plan["message"]


# ---------- API ----------


def test_set_and_clear_monthly_income(client):
    response = client.patch("/auth/me", json={"monthly_income": 1850.5})

    assert response.status_code == 200
    assert response.json()["monthly_income"] == "1850.50"
    assert client.patch("/auth/me", json={"monthly_income": None}).json()["monthly_income"] is None
    assert client.patch("/auth/me", json={"monthly_income": -5}).status_code == 422


def test_savings_endpoint(client, make_expense):
    client.patch("/auth/me", json={"monthly_income": 2000})
    make_expense(amount=500, expense_date="2020-01-15")

    data = client.get("/ml/savings").json()

    assert Decimal(data["income"]) == 2000
    assert Decimal(data["can_save"]) == Decimal(data["income"]) - Decimal(data["expected_spending"])


def test_savings_needs_login(anon_client):
    assert anon_client.get("/ml/savings").status_code == 401
