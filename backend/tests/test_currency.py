from datetime import date, timedelta
from decimal import Decimal

import pytest

from app import exchange
from app.currencies import CURRENCIES, check_places, format_money, InvalidAmountError
from app.importer import detect_currency

# Rates come from the fake_rates fixture in conftest.py (units per euro):
# GBP 0.85, USD 1.10 (1.00 before June 2026), JPY 160, KWD 0.33.


def upload(client, text, name="statement.csv", **params):
    return client.post(
        "/expenses/import", params=params, files={"file": (name, text.encode(), "text/csv")}
    )


# ---------- Currency list and formatting ----------


def test_currency_list_has_decimal_places(anon_client):
    response = anon_client.get("/currencies")

    assert response.status_code == 200
    by_code = {c["code"]: c for c in response.json()}
    assert len(by_code) == len(CURRENCIES) > 150
    assert by_code["GBP"] == {"code": "GBP", "name": "British pound", "decimals": 2}
    assert by_code["JPY"]["decimals"] == 0
    assert by_code["KWD"]["decimals"] == 3


@pytest.mark.parametrize(
    ("amount", "code", "expected"),
    [
        ("1234.5", "GBP", "£1,234.50"),
        ("1234.5", "JPY", "¥1,235"),
        ("12.5", "CHF", "CHF 12.50"),
        ("-3", "EUR", "-€3.00"),
        ("1.2345", "KWD", "KWD 1.235"),
    ],
)
def test_format_money(amount, code, expected):
    assert format_money(Decimal(amount), code) == expected


def test_check_places():
    assert check_places(Decimal("1200"), "JPY") == Decimal("1200")
    assert str(check_places(Decimal("12.5"), "GBP")) == "12.50"
    with pytest.raises(InvalidAmountError, match="JPY amounts have no decimal places"):
        check_places(Decimal("1200.5"), "JPY")


# ---------- Expenses in other currencies ----------


def test_new_users_use_pounds(client, make_expense, fake_rates):
    assert client.get("/auth/me").json()["base_currency"] == "GBP"

    expense = make_expense(amount=12.50)

    assert expense["currency"] == "GBP"
    assert expense["original_amount"] == expense["amount"] == "12.50"
    assert Decimal(expense["exchange_rate"]) == 1
    assert fake_rates == []  # no download needed


def test_expense_in_another_currency_is_converted(make_expense):
    expense = make_expense(amount=10, currency="eur", expense_date="2026-12-01")

    assert expense["currency"] == "EUR"
    assert expense["original_amount"] == "10.00"
    assert Decimal(expense["exchange_rate"]) == Decimal("0.85")
    assert expense["amount"] == "8.50"


def test_uses_the_rate_on_the_expense_date(make_expense):
    before = make_expense(amount=10, currency="USD", expense_date="2026-03-01")
    after = make_expense(amount=10, currency="USD", expense_date="2026-07-01")

    assert before["amount"] == "8.50"  # 0.85 / 1.00
    assert after["amount"] == "7.73"  # 0.85 / 1.10


def test_rates_are_cached_per_day(make_expense, fake_rates):
    make_expense(amount=10, currency="EUR", expense_date="2026-12-01")
    make_expense(amount=20, currency="USD", expense_date="2026-12-01")
    make_expense(amount=5, currency="EUR", expense_date="2026-12-02")

    assert fake_rates == [date(2026, 12, 1), date(2026, 12, 2)]


def test_future_dates_use_todays_rate(make_expense, fake_rates):
    make_expense(currency="EUR", expense_date=(date.today() + timedelta(days=30)).isoformat())

    assert fake_rates == [date.today()]


def test_rate_given_by_the_user_is_used(make_expense, fake_rates):
    expense = make_expense(amount=100, currency="EUR", exchange_rate="0.9")

    assert expense["amount"] == "90.00"
    assert fake_rates == []


def test_decimal_places_follow_the_currency(client, make_expense):
    assert make_expense(amount=1200, currency="JPY")["original_amount"] == "1200"
    assert make_expense(amount="1.234", currency="KWD")["original_amount"] == "1.234"

    for amount, currency in [("1200.5", "JPY"), ("1.234", "GBP")]:
        response = client.post(
            "/expenses", json={"amount": amount, "currency": currency, "category": "Food"}
        )
        assert response.status_code == 422
        assert currency in response.json()["detail"]


def test_unknown_currency_is_rejected(client):
    response = client.post("/expenses", json={"amount": 5, "currency": "ABC", "category": "Food"})

    assert response.status_code == 422


def test_missing_rate_saves_nothing(client, monkeypatch):
    def offline(day):
        raise exchange.RateUnavailableError("offline")

    monkeypatch.setattr(exchange, "fetch_rates", offline)

    response = client.post(
        "/expenses",
        json={"amount": 5, "currency": "EUR", "category": "Food", "expense_date": "2026-12-01"},
    )

    assert response.status_code == 503
    assert "Enter the rate yourself" in response.json()["detail"]
    assert client.get("/expenses").json() == []


def test_totals_add_up_in_the_base_currency(client, make_expense):
    make_expense(amount=10, currency="EUR", expense_date="2026-12-01")  # £8.50
    make_expense(amount=1.50)

    assert client.get("/stats/summary").json()["total"] == "10.00"


# ---------- Editing ----------


def test_changing_only_the_amount_keeps_the_rate(client, make_expense, fake_rates):
    expense = make_expense(amount=10, currency="EUR", expense_date="2026-12-01")

    response = client.patch(f"/expenses/{expense['id']}", json={"amount": 20})

    assert response.json()["amount"] == "17.00"
    assert fake_rates == [date(2026, 12, 1)]


def test_saving_the_same_date_and_currency_keeps_the_rate(client, make_expense, fake_rates):
    expense = make_expense(amount=10, currency="EUR", expense_date="2026-12-01")

    client.patch(
        f"/expenses/{expense['id']}",
        json={"note": "Cafe", "currency": "EUR", "expense_date": "2026-12-01"},
    )

    assert fake_rates == [date(2026, 12, 1)]


def test_changing_the_date_looks_up_that_days_rate(client, make_expense):
    expense = make_expense(amount=10, currency="USD", expense_date="2026-07-01")

    response = client.patch(f"/expenses/{expense['id']}", json={"expense_date": "2026-03-01"})

    assert response.json()["amount"] == "8.50"


def test_changing_the_currency_converts_again(client, make_expense):
    expense = make_expense(amount=10, expense_date="2026-12-01")

    response = client.patch(f"/expenses/{expense['id']}", json={"currency": "EUR"})

    body = response.json()
    assert (body["currency"], body["original_amount"], body["amount"]) == ("EUR", "10.00", "8.50")


# ---------- Changing the base currency ----------


def test_changing_base_currency_converts_everything(client, make_expense):
    make_expense(amount="8.50", expense_date="2026-12-01")
    make_expense(amount=10, currency="EUR", expense_date="2026-12-01")
    client.put("/budgets", json={"category": "Food", "amount": "170"})
    client.patch("/auth/me", json={"monthly_income": "1700"})

    response = client.patch("/auth/me", json={"base_currency": "EUR"})

    assert response.status_code == 200
    assert response.json()["base_currency"] == "EUR"
    assert response.json()["monthly_income"] == "2000.00"
    expenses = client.get("/expenses").json()
    assert sorted(e["amount"] for e in expenses) == ["10.00", "10.00"]
    euro = next(e for e in expenses if e["currency"] == "EUR")
    assert Decimal(euro["exchange_rate"]) == 1
    assert client.get("/budgets").json()[0]["amount"] == "200.00"
    assert client.get("/stats/summary").json()["total"] == "20.00"


def test_base_currency_without_decimals(client, make_expense):
    make_expense(amount="0.85", expense_date="2026-12-01")

    client.patch("/auth/me", json={"base_currency": "JPY"})

    assert client.get("/expenses").json()[0]["amount"] == "160"


def test_failed_base_currency_change_changes_nothing(client, make_expense, monkeypatch):
    make_expense(amount=10, expense_date="2026-12-01")

    def offline(day):
        raise exchange.RateUnavailableError("offline")

    monkeypatch.setattr(exchange, "fetch_rates", offline)
    response = client.patch("/auth/me", json={"base_currency": "USD"})

    assert response.status_code == 503
    assert client.get("/auth/me").json()["base_currency"] == "GBP"
    assert client.get("/expenses").json()[0]["amount"] == "10.00"


# ---------- Rate lookup ----------


def test_rate_endpoint(client, anon_client):
    response = client.get("/currencies/rate", params={"source": "EUR", "on": "2026-12-01"})

    assert response.status_code == 200
    assert response.json()["target"] == "GBP"
    assert Decimal(response.json()["rate"]) == Decimal("0.85")


def test_rate_endpoint_needs_login(anon_client):
    assert anon_client.get("/currencies/rate", params={"source": "EUR"}).status_code == 401


# ---------- Import ----------


def test_import_detects_the_currency_from_the_header(client):
    text = "Date,Description,Amount (USD)\n2026-07-01,Diner,-11.00\n"

    result = upload(client, text).json()

    assert (result["currency"], result["currency_source"]) == ("USD", "file")
    row = result["rows"][0]
    assert (row["amount"], row["currency"], row["base_amount"]) == ("11.00", "USD", "8.50")
    assert client.get("/expenses").json()[0]["currency"] == "USD"


def test_import_currency_can_be_chosen(client):
    text = "Date,Description,Amount\n2026-12-01,Cafe,-10.00\n"

    result = upload(client, text, dry_run=True, currency="EUR").json()

    assert (result["currency"], result["currency_source"]) == ("EUR", "chosen")
    assert result["rows"][0]["base_amount"] == "8.50"


def test_import_without_a_currency_uses_the_base(client):
    result = upload(client, "Date,Description,Amount\n2026-12-01,Tesco,-10.00\n").json()

    assert (result["currency"], result["currency_source"]) == ("GBP", "default")


def test_import_currency_column_per_row(client):
    text = (
        "Date,Description,Amount,Currency\n"
        "2026-12-01,Cafe,-10.00,EUR\n"
        "2026-12-01,Ramen,-1600,JPY\n"
        "2026-12-01,Sushi,-1600.50,JPY\n"
    )

    result = upload(client, text).json()

    assert [(r["currency"], r["base_amount"]) for r in result["rows"]] == [
        ("EUR", "8.50"),
        ("JPY", "8.50"),
    ]
    assert result["skipped"] == [{"row": 4, "reason": "JPY amounts have no decimal places."}]


def test_reimporting_a_foreign_statement_skips_duplicates(client):
    text = "Date,Description,Amount (EUR)\n2026-12-01,Cafe,-10.00\n"
    upload(client, text)

    result = upload(client, text).json()

    assert result["imported"] == 0
    assert result["skipped"] == [{"row": 2, "reason": "Already imported"}]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("<OFX><CURDEF>JPY<BANKTRANLIST>", "JPY"),
        ("Currency: CHF\n01/12 Coffee 4.50", "CHF"),
        ("01/12 Cafe €3.50\n02/12 Bar €4.00", "EUR"),
        ("01/12 Coffee 3.50 EUR\n02/12 Lunch 12.00 EUR", "EUR"),
        ("Paid US$12.00, then $3", "USD"),
        ("Date,Description,Amount\n2026-12-01,TESCO,-23.40", None),
    ],
)
def test_detect_currency(text, expected):
    assert detect_currency(text.encode(), "statement.csv") == expected
