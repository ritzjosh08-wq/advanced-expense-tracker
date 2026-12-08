"""Create (or reset) the shared demo account with realistic sample data.

Talks to the API over HTTP, so it works the same against your laptop or the live site,
and needs no database password. Uses only the standard library.

Usage (from backend/):
    DEMO_PASSWORD='any-long-random-string' python scripts/seed_demo.py https://ritvik-expense-api.onrender.com

The password is only needed to create the account: visitors (and later runs of this script)
log in with the demo login, which needs DEMO_EMAIL set on the API. Re-run the script any time
to reset the demo; once the account exists, DEMO_PASSWORD can be left out.
"""

import json
import os
import random
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

DEMO_EMAIL = os.getenv("DEMO_EMAIL", "demo.recruiter@example.com")
PROFILE = {"title": "Ms", "first_name": "Alex", "last_name": "Morgan", "occupation": "student"}
MONTHS = 8
MONTHLY_INCOME = 1650

# (category, note, low, high, times per month)
SPENDING = [
    ("Rent", "Unite Students rent", 620, 620, 1),
    ("Bills", "Octopus Energy", 38, 62, 1),
    ("Bills", "Vodafone", 18, 18, 1),
    ("Food", "Tesco", 14, 48, 5),
    ("Food", "Sainsbury's", 9, 35, 3),
    ("Food", "Pret A Manger", 4, 9, 3),
    ("Food", "Deliveroo", 14, 28, 2),
    ("Transport", "TfL", 3, 9, 6),
    ("Travel", "Trainline", 18, 46, 1),
    ("Entertainment", "Netflix", 10.99, 10.99, 1),
    ("Entertainment", "Spotify", 11.99, 11.99, 1),
    ("Entertainment", "Odeon cinema", 9, 16, 1),
    ("Shopping", "Amazon", 8, 45, 2),
    ("Shopping", "Primark", 12, 40, 1),
]
# One-off purchases that the anomaly detector should flag: (months ago, day, category, note, amount)
ONE_OFFS = [
    (2, 14, "Shopping", "New laptop - Currys", 749.00),
    (4, 22, "Travel", "Flight home - British Airways", 189.00),
]
# A weekend in Paris, paid in euros: shows the multi-currency conversion.
# (months ago, day, category, note, amount in EUR)
PARIS_WEEKEND = [
    (3, 11, "Food", "Boulangerie, Paris", 6.80),
    (3, 11, "Transport", "RATP Metro day pass", 8.65),
    (3, 12, "Food", "Cafe de Flore, Paris", 18.40),
]
BUDGETS = {"Food": 320, "Entertainment": 45, "Shopping": 120, "Transport": 50}


class Api:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")
        self.token: str | None = None

    def call(self, method: str, path: str, body: dict | None = None, form: bool = False):
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        data = None
        if body is not None and form:
            data = urllib.parse.urlencode(body).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        elif body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(self.base_url + path, data, headers, method=method)
        # Free-tier servers can take a minute to wake up.
        with urllib.request.urlopen(request, timeout=120) as response:
            raw = response.read()
            return json.loads(raw) if raw else None


def month_start(months_ago: int, today: date) -> date:
    year, month = today.year, today.month - months_ago
    while month < 1:
        year, month = year - 1, month + 12
    return date(year, month, 1)


def build_expenses(today: date) -> list[dict]:
    rng = random.Random(42)  # same data every run
    expenses = []
    for months_ago in range(MONTHS - 1, -1, -1):
        start = month_start(months_ago, today)
        last_day = today.day if months_ago == 0 else 28
        for category, note, low, high, times in SPENDING:
            for _ in range(times):
                day = rng.randint(1, last_day)
                amount = round(rng.uniform(low, high), 2)
                expenses.append(
                    {"amount": amount, "category": category, "note": note,
                     "expense_date": (start + timedelta(days=day - 1)).isoformat()}
                )
    for months_ago, day, category, note, amount in ONE_OFFS:
        start = month_start(months_ago, today)
        expenses.append({"amount": amount, "category": category, "note": note,
                         "expense_date": start.replace(day=day).isoformat()})
    for months_ago, day, category, note, amount in PARIS_WEEKEND:
        start = month_start(months_ago, today)
        expenses.append({"amount": amount, "category": category, "note": note, "currency": "EUR",
                         "expense_date": start.replace(day=day).isoformat()})
    return expenses


def log_in_with_demo_button(api: Api) -> bool:
    """Use POST /auth/demo when the API has the demo account set up."""
    try:
        if not api.call("GET", "/auth/demo")["enabled"]:
            return False
    except urllib.error.HTTPError:
        return False  # an older API without the demo endpoints
    api.token = api.call("POST", "/auth/demo")["access_token"]
    return True


def log_in_or_register(api: Api, password: str) -> None:
    credentials = {"username": DEMO_EMAIL, "password": password}
    try:
        api.token = api.call("POST", "/auth/login", credentials, form=True)["access_token"]
        return
    except urllib.error.HTTPError as error:
        if error.code != 401:
            raise
    try:
        api.call("POST", "/auth/register", {**PROFILE, "email": DEMO_EMAIL, "password": password})
    except urllib.error.HTTPError as error:
        if error.code == 409:
            sys.exit(f"{DEMO_EMAIL} already exists with a different password.")
        raise
    api.token = api.call("POST", "/auth/login", credentials, form=True)["access_token"]


def reset_data(api: Api) -> None:
    for expense in api.call("GET", "/expenses"):
        api.call("DELETE", f"/expenses/{expense['id']}")
    for budget in api.call("GET", "/budgets"):
        api.call("DELETE", f"/budgets/{budget['id']}")


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    api = Api(sys.argv[1])
    print(f"Waking {api.base_url} …")
    api.call("GET", "/")
    if not log_in_with_demo_button(api):
        password = os.getenv("DEMO_PASSWORD")
        if not password or len(password) < 12:
            sys.exit("Set DEMO_PASSWORD to a random string of at least 12 characters.")
        log_in_or_register(api, password)
    print(f"Logged in as {DEMO_EMAIL}; clearing old demo data …")
    reset_data(api)
    api.call("PATCH", "/auth/me", {"base_currency": "GBP"})

    expenses = build_expenses(date.today())
    for i, expense in enumerate(expenses, 1):
        api.call("POST", "/expenses", expense)
        print(f"\rAdded {i}/{len(expenses)} expenses", end="", flush=True)
    print()
    for category, amount in BUDGETS.items():
        api.call("PUT", "/budgets", {"category": category, "amount": amount})
    api.call("PATCH", "/auth/me", {"monthly_income": MONTHLY_INCOME})
    print(f"Done: {len(expenses)} expenses, {len(BUDGETS)} budgets, income £{MONTHLY_INCOME}.")


if __name__ == "__main__":
    main()
