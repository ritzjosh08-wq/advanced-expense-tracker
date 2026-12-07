from datetime import date
from decimal import Decimal

from app import ml


# ---------- Unit tests ----------


def test_classifier_uses_seed_knowledge():
    model = ml.CategoryClassifier.train([])

    assert model.predict("TESCO STORES 2041")[0] == "Food"
    assert model.predict("Uber trip")[0] == "Travel"
    assert model.predict("NETFLIX.COM")[0] == "Entertainment"


def test_classifier_learns_from_user_examples():
    model = ml.CategoryClassifier.train([("Gym membership PureGym", "Health")] * 3)

    assert model.predict("puregym monthly")[0] == "Health"


def test_classifier_returns_nothing_for_unknown_words():
    model = ml.CategoryClassifier.train([])

    assert model.predict("xyzzy qwerty") == (None, 0.0)
    assert model.predict("") == (None, 0.0)


def test_forecast_with_no_history():
    result = ml.forecast_next_month([], date(2026, 12, 7))

    assert result["predicted"] is None
    assert result["method"] == "none"
    assert result["month"] == "2027-01"


def test_forecast_uses_trend_and_ignores_current_month():
    monthly = [
        {"month": "2026-08", "total": Decimal("100"), "count": 1},
        {"month": "2026-09", "total": Decimal("200"), "count": 1},
        {"month": "2026-10", "total": Decimal("300"), "count": 1},
        {"month": "2026-11", "total": Decimal("400"), "count": 1},
        {"month": "2026-12", "total": Decimal("5"), "count": 1},  # in progress
    ]

    result = ml.forecast_next_month(monthly, date(2026, 12, 7))

    assert result["method"] == "trend"
    assert result["predicted"] == Decimal("600.0")  # +100 a month, two steps on
    assert result["current_month_spent"] == Decimal("5")
    assert result["based_on_months"] == 4


def test_forecast_fills_missing_months_with_zero():
    monthly = [
        {"month": "2026-10", "total": Decimal("90"), "count": 1},
        {"month": "2026-12", "total": Decimal("30"), "count": 1},
    ]

    result = ml.forecast_next_month(monthly, date(2027, 1, 3))

    assert [row["month"] for row in result["history"]] == ["2026-10", "2026-11", "2026-12"]
    assert result["history"][1]["total"] == 0


def test_find_anomalies_flags_large_outlier():
    expenses = [(i, "Food", Decimal(a)) for i, a in enumerate([10, 12, 11, 9, 13, 10, 95])]

    found = ml.find_anomalies(expenses)

    assert [a.expense_id for a in found] == [6]
    assert found[0].typical == Decimal("11")


def test_find_anomalies_needs_enough_history():
    expenses = [(1, "Food", Decimal(10)), (2, "Food", Decimal(500))]

    assert ml.find_anomalies(expenses) == []


def test_find_anomalies_with_identical_amounts():
    expenses = [(i, "Rent", Decimal(650)) for i in range(6)] + [(99, "Rent", Decimal(1950))]

    assert [a.expense_id for a in ml.find_anomalies(expenses)] == [99]


# ---------- API ----------


def test_categorise_endpoint(client):
    response = client.get("/ml/categorise", params={"note": "Tesco Express"})

    assert response.status_code == 200
    assert response.json()["category"] == "Food"
    assert response.json()["confidence"] > 0.5


def test_categorise_learns_from_user(client, make_expense):
    for _ in range(3):
        make_expense(note="Vet bill", category="Pets")

    assert client.get("/ml/categorise", params={"note": "vet"}).json()["category"] == "Pets"


def test_forecast_endpoint(client, make_expense):
    make_expense(amount=100, expense_date="2020-01-10")

    data = client.get("/ml/forecast").json()

    assert data["method"] in {"average", "trend"}
    assert Decimal(data["predicted"]) >= 0


def test_anomalies_endpoint(client, make_expense):
    for amount in [10, 12, 11, 9, 13]:
        make_expense(amount=amount, category="Food")
    big = make_expense(amount=150, category="Food", note="Big shop")

    data = client.get("/ml/anomalies").json()

    assert [a["expense"]["id"] for a in data] == [big["id"]]
    assert "Food" in data[0]["reason"]


def test_ml_endpoints_need_login(anon_client):
    assert anon_client.get("/ml/forecast").status_code == 401
    assert anon_client.get("/ml/categorise", params={"note": "x"}).status_code == 401
