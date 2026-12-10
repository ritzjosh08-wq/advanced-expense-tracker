"""Unusual expenses that leave out fixed costs, recurring payments and expected items."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.analytics import anomalies

# ---------- The detector ----------

START = date(2026, 8, 1)


def _shopping_history(first_id: int = 1) -> list[anomalies.Item]:
    """Six ordinary Shopping expenses over about three months, at different shops."""
    amounts = [20, 24, 22, 26, 21, 25]
    shops = ["ARGOS", "PRIMARK", "TK MAXX", "ZARA", "H&M", "NEXT"]
    return [
        anomalies.Item(first_id + n, "Shopping", Decimal(a), shops[n], "GBP", "GBP", START + timedelta(days=15 * n))
        for n, a in enumerate(amounts)
    ]


def test_a_one_off_spike_is_flagged_with_its_reason():
    items = _shopping_history()
    items.append(anomalies.Item(99, "Shopping", Decimal("75.00"), "CURRYS PC WORLD", "GBP", "GBP", date(2026, 11, 20)))

    found = anomalies.find(items)

    assert [f.expense_id for f in found] == [99]
    assert found[0].reason == "3.3× your usual Shopping spend (£23 avg)"
    assert "The only payment to CURRYS PC WORLD" in found[0].reasons


def test_essential_categories_are_never_flagged():
    rent = [anomalies.Item(n, "Rent", Decimal(650), "LANDLORD", "GBP", "GBP", START + timedelta(days=30 * n))
            for n in range(6)]
    rent.append(anomalies.Item(99, "Rent", Decimal(1950), "DEPOSIT FOR NEW FLAT", "GBP", "GBP", date(2027, 2, 5)))

    assert anomalies.find(rent) == []
    # Taking Rent off the essential list shows it again.
    assert [f.expense_id for f in anomalies.find(rent, essential=["Bills"])] == [99]


@pytest.mark.parametrize("category", ["Bills", "Phone", "Subscriptions", "Education", "Insurance", "Loans"])
def test_every_default_essential_category_is_skipped(category):
    items = [anomalies.Item(n, category, Decimal(20 + n % 3), f"SHOP {chr(65 + n)}", "GBP", "GBP",
                            START + timedelta(days=15 * n)) for n in range(6)]
    items.append(anomalies.Item(99, category, Decimal(400), "ONE OFF", "GBP", "GBP", date(2026, 11, 20)))

    assert anomalies.find(items) == []


def test_recurring_payments_are_not_flagged():
    items = _shopping_history()
    # A new monthly plan, far above the usual Shopping spend, charged twice a month apart.
    items += [
        anomalies.Item(90, "Shopping", Decimal("79.99"), "PELOTON MEMBERSHIP", "GBP", "GBP", date(2026, 10, 3)),
        anomalies.Item(91, "Shopping", Decimal("84.99"), "PELOTON MEMBERSHIP", "GBP", "GBP", date(2026, 11, 3)),
    ]

    assert anomalies.find(items) == []


def test_two_unrelated_large_payments_at_one_shop_are_still_flagged():
    items = _shopping_history()
    items += [
        anomalies.Item(90, "Shopping", Decimal(80), "JOHN LEWIS", "GBP", "GBP", date(2026, 9, 3)),
        anomalies.Item(91, "Shopping", Decimal(160), "JOHN LEWIS", "GBP", "GBP", date(2026, 11, 20)),
    ]

    assert {f.expense_id for f in anomalies.find(items)} >= {91}


def test_merchant_history_is_the_yardstick_when_there_is_enough():
    items = _shopping_history()
    items += [anomalies.Item(50 + n, "Shopping", Decimal(10), "POUNDLAND", "GBP", "GBP", START + timedelta(days=11 * n))
              for n in range(4)]
    items.append(anomalies.Item(99, "Shopping", Decimal(60), "POUNDLAND", "GBP", "GBP", date(2026, 11, 28)))

    found = anomalies.find(items)

    assert [f.expense_id for f in found] == [99]
    assert found[0].reason == "6.0× your usual spend at POUNDLAND (£10 avg)"


def test_not_enough_history_means_no_flags():
    # Six expenses, but all in the last two weeks: too soon to know what is usual.
    items = [anomalies.Item(n, "Shopping", Decimal(20 + n), f"SHOP {n}", "GBP", "GBP", date(2026, 11, 1) + timedelta(days=2 * n))
             for n in range(6)]
    items.append(anomalies.Item(99, "Shopping", Decimal(300), "BIG TV", "GBP", "GBP", date(2026, 11, 14)))

    assert anomalies.find(items) == []


def test_expected_items_are_not_flagged():
    items = _shopping_history()
    items.append(anomalies.Item(99, "Shopping", Decimal(75), "CURRYS", "GBP", "GBP", date(2026, 11, 20), expected=True))

    assert anomalies.find(items) == []


# ---------- The API ----------


def _history(make_expense):
    """Ordinary Shopping and Rent over three months, plus one big laptop and a big rent month."""
    for n, (amount, shop) in enumerate(zip([20, 24, 22, 26, 21, 25], ["ARGOS", "PRIMARK", "TK MAXX", "ZARA", "H&M", "NEXT"])):
        make_expense(amount=amount, category="Shopping", note=shop,
                     expense_date=(START + timedelta(days=15 * n)).isoformat())
    for month in ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]:
        make_expense(amount=650, category="Rent", note="LANDLORD", expense_date=f"{month}-01")
    laptop = make_expense(amount=90, category="Shopping", note="CURRYS PC WORLD 1234", expense_date="2026-11-20")
    rent = make_expense(amount=1950, category="Rent", note="LANDLORD", expense_date="2026-12-01")
    return laptop, rent


def _unusual_ids(client) -> list[int]:
    return [a["expense"]["id"] for a in client.get("/ml/anomalies").json()]


def test_rent_is_never_flagged_but_a_spike_is(client, make_expense):
    laptop, rent = _history(make_expense)

    data = client.get("/ml/anomalies").json()

    assert [a["expense"]["id"] for a in data] == [laptop["id"]]
    assert data[0]["reason"].startswith("3.9× your usual Shopping spend (£")


@pytest.mark.parametrize("scope", ["this", "merchant", "category"])
def test_marking_expected_hides_the_item_and_undo_restores_it(client, make_expense, scope):
    laptop, _ = _history(make_expense)
    assert _unusual_ids(client) == [laptop["id"]]  # cached now

    response = client.post(f"/expenses/{laptop['id']}/expected", json={"scope": scope, "label": "New laptop"})
    assert response.status_code == 200, response.text
    assert response.json()["scope"] == scope
    assert (response.json()["rule"] is None) == (scope == "this")

    assert _unusual_ids(client) == []  # the cache noticed the change
    listed = {e["id"]: e for e in client.get("/expenses").json()}
    assert listed[laptop["id"]]["expected"] is True
    assert listed[laptop["id"]]["expected_label"] == "New laptop"
    assert listed[laptop["id"]]["expected_scope"] == scope

    assert client.delete(f"/expenses/{laptop['id']}/expected", params={"scope": scope}).status_code == 204
    assert _unusual_ids(client) == [laptop["id"]]
    assert {e["id"]: e for e in client.get("/expenses").json()}[laptop["id"]]["expected"] is False


def test_merchant_rule_covers_other_payments_to_the_same_merchant(client, make_expense):
    laptop, _ = _history(make_expense)
    client.post(f"/expenses/{laptop['id']}/expected", json={"scope": "merchant"})
    other = make_expense(amount=95, category="Shopping", note="CURRYS PC WORLD 0042", expense_date="2026-12-02")
    unrelated = make_expense(amount=12, category="Shopping", note="ARGOS", expense_date="2026-12-02")

    listed = {e["id"]: e for e in client.get("/expenses").json()}

    assert listed[other["id"]]["expected_scope"] == "merchant"
    assert listed[unrelated["id"]]["expected"] is False
    assert other["id"] not in _unusual_ids(client)


def test_category_rule_hides_the_whole_category(client, make_expense):
    laptop, _ = _history(make_expense)
    client.post(f"/expenses/{laptop['id']}/expected", json={"scope": "category", "label": "Moving house"})

    rules = client.get("/insights/expected-rules").json()["rules"]

    assert [(r["kind"], r["value"], r["label"]) for r in rules] == [("category", "shopping", "Moving house")]
    assert _unusual_ids(client) == []


def test_rules_can_be_listed_and_removed(client, make_expense):
    laptop, _ = _history(make_expense)
    client.post(f"/expenses/{laptop['id']}/expected", json={"scope": "merchant", "label": "Work kit"})
    settings = client.get("/insights/expected-rules").json()
    assert [(r["kind"], r["value"]) for r in settings["rules"]] == [("merchant", "currys pc")]
    assert "Rent" in settings["essential_categories"]
    assert _unusual_ids(client) == []

    updated = client.put("/insights/expected-rules", json={"remove_rule_ids": [settings["rules"][0]["id"]]}).json()

    assert updated["rules"] == []
    assert _unusual_ids(client) == [laptop["id"]]


def test_essential_categories_can_be_edited_and_restored(client, make_expense):
    laptop, rent = _history(make_expense)

    updated = client.put("/insights/expected-rules", json={"essential_categories": ["Bills", "bills", "Phone"]}).json()
    assert updated["essential_categories"] == ["Bills", "Phone"]
    assert rent["id"] in _unusual_ids(client)  # Rent is no longer essential

    restored = client.put("/insights/expected-rules", json={"reset_essential_categories": True}).json()
    assert restored["essential_categories"] == restored["default_essential_categories"]
    assert rent["id"] not in _unusual_ids(client)


def test_another_users_expense_cannot_be_flagged(client, make_expense, register_and_login):
    mine = make_expense(amount=40, category="Shopping", note="ARGOS")
    other_user = register_and_login("someone.else@example.com")

    assert client.post(f"/expenses/{mine['id']}/expected", json={"scope": "this"}, headers=other_user).status_code == 404
    assert client.post(f"/expenses/{mine['id']}/expected", json={"scope": "merchant"}, headers=other_user).status_code == 404
    assert client.delete(f"/expenses/{mine['id']}/expected", headers=other_user).status_code == 404
    assert client.get("/insights/expected-rules", headers=other_user).json()["rules"] == []
    assert client.get(f"/expenses/{mine['id']}").json()["expected"] is False


def test_another_users_rules_cannot_be_removed(client, make_expense, register_and_login):
    laptop, _ = _history(make_expense)
    rule = client.post(f"/expenses/{laptop['id']}/expected", json={"scope": "merchant"}).json()["rule"]
    other_user = register_and_login("someone.else@example.com")

    client.put("/insights/expected-rules", json={"remove_rule_ids": [rule["id"]]}, headers=other_user)

    assert len(client.get("/insights/expected-rules").json()["rules"]) == 1


def test_merchant_rule_needs_a_description(client, make_expense):
    expense = make_expense(amount=40, category="Shopping", note=None)

    response = client.post(f"/expenses/{expense['id']}/expected", json={"scope": "merchant"})

    assert response.status_code == 422


def test_label_is_limited(client, make_expense):
    expense = make_expense(amount=40)

    response = client.post(f"/expenses/{expense['id']}/expected", json={"scope": "this", "label": "x" * 61})

    assert response.status_code == 422


def test_expected_items_still_count_in_the_forecast(client, make_expense):
    for month in ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]:
        make_expense(amount=500, category="Rent", note="Rent", expense_date=f"{month}-01")
    before = client.get("/ml/forecast").json()["predicted"]
    rent = client.get("/expenses").json()[0]

    client.post(f"/expenses/{rent['id']}/expected", json={"scope": "category"})

    assert client.get("/ml/forecast").json()["predicted"] == before
    assert Decimal(client.get("/stats/summary").json()["total"]) == Decimal(2500)
