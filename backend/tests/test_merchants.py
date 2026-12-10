"""Merchant keyword rules for imported bank descriptions."""

import pytest

from app import merchants


@pytest.mark.parametrize("description, category", [
    ("TESCO STORES 2041 LIVERPOOL", "Groceries"),
    ("TESCO MOBILE", "Phone"),  # longest keyword wins
    ("UBER *TRIP HELP.UBER.COM", "Transport"),
    ("UBER* EATS", "Food"),  # banks' asterisks don't hide the words
    ("UBER EATS ORDER", "Food"),
    ("ENTERPRISE RENT-A-CAR LHR", "Transport"),  # not Rent
    ("RENT DECEMBER FLAT 2", "Rent"),
    ("SHELL ENERGY RETAIL", "Bills"),
    ("SHELL KINGSWAY", "Transport"),
    ("WATERSTONES PICCADILLY", "Education"),
    ("THAMES WATER", "Bills"),
    ("AMZN MKTP UK*AB12CD", "Shopping"),
    ("AMAZON PRIME*1A2B3", "Subscriptions"),
    ("AMAZON FRESH", "Groceries"),
    ("PAYPAL *NETFLIX.COM", "Subscriptions"),
    ("PUREGYM LTD", "Gym"),
    ("BOOTS 1234", "Health"),
    ("AVIVA LIFE & PENSIONS", "Insurance"),
    ("STUDENT LOANS COMPANY", "Loans"),
    ("SWIGGY INSTAMART", "Groceries"),
    ("SWIGGY BANGALORE", "Food"),
    ("ZOMATO ONLINE", "Food"),
    ("FLIPKART INTERNET", "Shopping"),
    ("IRCTC WEB", "Travel"),
    ("AIRTEL PAYMENTS", "Phone"),
    ("CAFE COFFEE DAY", "Coffee"),
    ("O2 ACADEMY BRIXTON", "Entertainment"),
])
def test_known_merchants(description, category):
    assert merchants.category_for(description) == category


@pytest.mark.parametrize("description", [
    "CURRENT ACCOUNT TRANSFER",  # "rent" only as a whole word
    "PARENTPAY SCHOOL MEALS",
    "LEON SMITH",  # a person, not the restaurant
    "SPARKS LTD",  # "sparks" isn't "spar"
    "MYSTERY SHOP",
    "",
    None,
])
def test_no_false_matches(description):
    assert merchants.category_for(description) is None


def test_merchant_key_drops_store_numbers():
    assert merchants.merchant_key("TESCO STORES 2041 LIVERPOOL") == "tesco stores liverpool"
    assert merchants.merchant_key("TESCO STORES 0099 LIVERPOOL") == "tesco stores liverpool"
