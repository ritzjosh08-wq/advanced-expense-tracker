"""Each user's own icons for categories."""

import pytest


def test_no_icons_to_start_with(client):
    assert client.get("/categories/icons").json() == {}


def test_pick_change_and_clear_an_icon(client, make_expense):
    make_expense(category="food")
    assert client.put("/categories/food/icon", json={"icon": "🍜"}).status_code == 204
    assert client.get("/categories/icons").json() == {"Food": "🍜"}

    client.put("/categories/Food/icon", json={"icon": "lucide:utensils"})
    assert client.get("/categories/icons").json() == {"Food": "lucide:utensils"}

    client.put("/categories/Food/icon", json={"icon": None})
    assert client.get("/categories/icons").json() == {}


def test_icons_are_per_user(client, make_expense, register_and_login):
    make_expense(category="travel")
    client.put("/categories/Travel/icon", json={"icon": "🧳"})
    other = register_and_login("other@example.com")
    assert client.get("/categories/icons", headers=other).json() == {}


def test_unknown_category(client):
    assert client.put("/categories/Nowhere/icon", json={"icon": "🧳"}).status_code == 404


@pytest.mark.parametrize("icon", ["", "abc", "<b>", "lucide:Bad_Name", "lucide:", "🍜" * 17, "🍜a"])
def test_only_emoji_or_offered_icons(client, make_expense, icon):
    make_expense(category="food")
    assert client.put("/categories/Food/icon", json={"icon": icon}).status_code == 422


@pytest.mark.parametrize("icon", ["👩‍💻", "🇬🇧", "☕️", "lucide:shopping-bag"])
def test_complex_emoji_are_accepted(client, make_expense, icon):
    make_expense(category="food")
    assert client.put("/categories/Food/icon", json={"icon": icon}).status_code == 204
    assert client.get("/categories/icons").json() == {"Food": icon}


def test_icons_need_sign_in(anon_client):
    assert anon_client.get("/categories/icons").status_code == 401
    assert anon_client.put("/categories/Food/icon", json={"icon": "🍜"}).status_code == 401
