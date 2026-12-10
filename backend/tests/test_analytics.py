"""The scikit-learn / statsmodels models in app/analytics. All seeded, so results are exact."""

from datetime import date, timedelta
from decimal import Decimal

import numpy as np
import pytest

from app.analytics import anomalies, forecasting, personas, synthetic

# ---------- Synthetic data ----------


def test_generator_is_deterministic():
    first = synthetic.generate_population(users=6, months=3, seed=7)
    again = synthetic.generate_population(users=6, months=3, seed=7)
    other = synthetic.generate_population(users=6, months=3, seed=8)

    assert first == again
    assert first != other


def test_generator_rows_are_consistent():
    rows = synthetic.generate_user(4, synthetic.ARCHETYPE_BY_NAME["Globetrotter"], seed=1,
                                   home_currency="GBP")

    assert {r["archetype"] for r in rows} == {"Globetrotter"}
    assert all(r["base_currency"] == "GBP" for r in rows)
    assert all(date(2025, 12, 1) <= r["expense_date"] < date(2026, 12, 1) for r in rows)
    foreign = [r for r in rows if r["currency"] != "GBP"]
    assert foreign, "a globetrotter travels abroad"
    for row in foreign:  # converted at the fixed reference rate
        expected = float(row["amount"]) / synthetic.REFERENCE_RATES[row["currency"]]
        assert float(row["base_amount"]) == pytest.approx(expected, abs=0.01)
    jpy = [r for r in foreign if r["currency"] == "JPY"]
    assert all(r["amount"] == r["amount"].to_integral_value() for r in jpy)


def test_bank_style_notes_look_like_statements():
    rng = np.random.default_rng(0)
    notes = {synthetic.bank_style("Sainsbury's", rng) for _ in range(30)}

    assert all(n.isupper() and "'" not in n for n in notes)
    assert "CARD PAYMENT TO SAINSBURYS" in notes


# ---------- Forecast ----------

TODAY = date(2026, 12, 8)


def _months(values: list[float], last="2026-11") -> list[dict]:
    year, month = map(int, last.split("-"))
    rows = []
    for value in reversed(values):
        rows.append({"month": f"{year}-{month:02d}", "total": Decimal(str(value)), "count": 1})
        year, month = (year, month - 1) if month > 1 else (year - 1, 12)
    return rows[::-1]


def test_forecast_has_intervals_that_contain_the_prediction():
    rng = np.random.default_rng(0)
    values = list(1000 + rng.normal(0, 80, 12))

    result = forecasting.forecast(_months(values), TODAY)

    low80, high80 = result["interval_80"]["lower"], result["interval_80"]["upper"]
    low95, high95 = result["interval_95"]["lower"], result["interval_95"]["upper"]
    assert low95 <= low80 <= result["predicted"] <= high80 <= high95
    assert result["month"] == "2027-01"
    assert result["method"] == result["backtest"]["chosen"]


def test_backtest_prefers_the_trend_for_a_steady_rise():
    result = forecasting.forecast(_months([100, 200, 300, 400, 500, 600, 700, 800]), TODAY)

    assert result["method"] == "trend"
    assert result["predicted"] == Decimal("1000.0")  # two steps past 800
    test = result["backtest"]
    assert test["chosen"] == "trend"
    assert test["models"][-1]["method"] == "naive"
    assert test["skill"] == 1.0  # a perfect line: no error at all
    assert result["interval_80"]["lower"] == result["interval_80"]["upper"]


def test_backtest_prefers_the_average_for_noisy_flat_spending():
    rng = np.random.default_rng(1)
    result = forecasting.forecast(_months(list(800 + rng.normal(0, 150, 9))), TODAY)

    assert result["backtest"]["chosen"] == "average"
    assert result["backtest"]["skill"] > 0  # better than repeating last month


def test_forecast_with_little_history_has_no_backtest():
    result = forecasting.forecast(_months([300, 320]), TODAY)

    assert result["backtest"] is None
    assert result["method"] == "average"
    assert result["interval_95"] is not None


def test_forecast_without_history():
    result = forecasting.forecast([], TODAY)

    assert result["predicted"] is None
    assert result["interval_80"] is None


# ---------- Anomalies ----------


def _items(rows):
    return [anomalies.Item(i, r["category"], r["base_amount"], r["note"], r["currency"],
                           r["base_currency"]) for i, r in enumerate(rows)]


def test_isolation_forest_finds_planted_anomalies():
    found, planted = set(), set()
    for user in range(12):
        rows = synthetic.generate_user(user, synthetic.ARCHETYPES[user % 6], seed=42)
        found |= {(user, f.expense_id) for f in anomalies.find(_items(rows))}
        planted |= {(user, i) for i, r in enumerate(rows) if r["is_anomaly"]}

    assert planted
    assert len(found & planted) / len(planted) >= 0.9  # recall
    assert len(found & planted) / len(found) >= 0.4  # precision


def test_anomaly_reasons_explain_the_finding():
    rows = [anomalies.Item(i, "Food", Decimal(10 + i % 5), "Tesco", "GBP", "GBP")
            for i in range(40)]
    rows.append(anomalies.Item(99, "Food", Decimal(400), "Le Gourmet", "EUR", "GBP"))

    found = anomalies.find(rows)

    assert [f.expense_id for f in found] == [99]
    assert found[0].method == "isolation_forest"
    assert found[0].reasons == [
        "33.3× your usual Food spend (£12 avg)",
        "Your largest Food expense",
        "The only payment to Le Gourmet",
        "Paid in EUR",
    ]


def test_small_data_falls_back_to_the_robust_rule():
    rows = [anomalies.Item(i, "Food", Decimal(a), "Tesco") for i, a in enumerate([10, 12, 11, 9, 13])]
    rows.append(anomalies.Item(9, "Food", Decimal(150), "Big shop"))

    found = anomalies.find(rows)

    assert [(f.expense_id, f.method) for f in found] == [(9, "robust_z")]


def test_merchant_key_ignores_case_and_numbers():
    assert anomalies.merchant_key("TESCO STORES 2041") == anomalies.merchant_key("Tesco Stores 99")


# ---------- Personas ----------


def _spends(rows):
    return [personas.Spend(r["expense_date"], r["category"],
                           float(r["base_amount"]) / personas.reference_rate(r["base_currency"]),
                           r["currency"] != r["base_currency"]) for r in rows]


@pytest.mark.parametrize("archetype", [a.name for a in synthetic.ARCHETYPES])
def test_a_new_synthetic_person_gets_their_archetype(archetype):
    rows = synthetic.generate_user(1000, synthetic.ARCHETYPE_BY_NAME[archetype], seed=99)

    result = personas.persona(_spends(rows))

    assert result["status"] == "ok"
    assert result["persona"] == archetype
    assert result["traits"]
    assert result["model"]["silhouette"] > 0.5


def test_saved_persona_model_is_loaded(tmp_path, monkeypatch):
    saved = tmp_path / "personas.joblib"
    personas.save_default(saved)
    monkeypatch.setattr(personas, "SAVED_MODEL", saved)
    monkeypatch.setattr(personas, "fit", lambda *a, **k: pytest.fail("refitted instead of loading"))
    personas.default_model.cache_clear()
    try:
        assert personas.default_model().names
    finally:
        personas.default_model.cache_clear()


def test_persona_needs_enough_data():
    spends = [personas.Spend(date(2026, 11, 1) + timedelta(days=i), "Food", 5.0) for i in range(5)]

    assert personas.persona(spends)["status"] == "not_enough_data"


# ---------- Endpoints ----------


def _add_month_of_spending(make_expense, month: str):
    for day in range(1, 11):
        make_expense(amount=8 + day % 4, category="Food", note="Tesco",
                     expense_date=f"{month}-{day:02d}")
    make_expense(amount=600, category="Rent", note="Rent", expense_date=f"{month}-01")


def test_forecast_endpoint_returns_intervals(client, make_expense):
    for month in ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]:
        make_expense(amount=500, category="Rent", note="Rent", expense_date=f"{month}-01")

    data = client.get("/ml/forecast").json()

    assert data["interval_80"] is not None
    assert data["backtest"]["months_tested"] >= 1


def test_anomalies_endpoint_explains_with_isolation_forest(client, make_expense):
    for month in ["2026-09", "2026-10", "2026-11"]:
        _add_month_of_spending(make_expense, month)
    big = make_expense(amount=450, category="Food", note="Wedding dinner",
                       expense_date="2026-11-20")

    data = client.get("/ml/anomalies").json()

    assert [a["expense"]["id"] for a in data] == [big["id"]]
    assert data[0]["method"] == "isolation_forest"
    assert "The only payment to Wedding dinner" in data[0]["reasons"]




def test_persona_endpoint(client, make_expense):
    assert client.get("/ml/persona").json()["status"] == "not_enough_data"

    for month in ["2026-10", "2026-11"]:
        _add_month_of_spending(make_expense, month)

    data = client.get("/ml/persona").json()
    assert data["status"] == "ok"
    assert data["persona"] in synthetic.ARCHETYPE_BY_NAME


def test_new_ml_endpoints_need_login(anon_client):
    assert anon_client.get("/ml/persona").status_code == 401
