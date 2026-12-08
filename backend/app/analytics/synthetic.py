"""A seeded generator of realistic personal spending, in several currencies.

Used to train the spending personas, in the tests, and in notebooks/analysis.ipynb.
The same seed always gives the same data. Each synthetic person has:

* an archetype (how they spend: a student saver, a foodie, a globetrotter...),
* a home currency (their base currency), and
* trips abroad, paid in the local currency and converted at fixed reference rates.

A few one-off large purchases are marked ``is_anomaly`` so anomaly detection can be scored.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

import numpy as np

from app.currencies import round_money

# Units of each currency per 1 GBP. Fixed, so generated data never depends on the network.
REFERENCE_RATES = {
    "GBP": 1.0, "EUR": 1.17, "USD": 1.27, "INR": 106.0, "JPY": 190.0, "CHF": 1.12, "AUD": 1.93,
}

MERCHANTS = {
    "Rent": ["Rent - landlord", "Unite Students rent", "Mortgage payment"],
    "Utilities": ["Octopus Energy", "Vodafone", "Thames Water", "Council Tax", "BT Broadband"],
    "Food": ["Tesco", "Sainsbury's", "Lidl", "Aldi", "Waitrose", "Pret A Manger", "Greggs",
             "Deliveroo", "Nando's", "Uber Eats", "Costa Coffee", "Wagamama"],
    "Transport": ["TfL", "Uber", "Bolt", "Shell petrol", "National Rail", "Stagecoach bus"],
    "Travel": ["Trainline", "easyJet", "Ryanair", "British Airways", "Airbnb", "Booking.com",
               "Premier Inn"],
    "Entertainment": ["Netflix", "Spotify", "Odeon cinema", "Steam", "Ticketmaster", "PureGym",
                      "Vue cinema"],
    "Shopping": ["Amazon", "Primark", "ASOS", "Argos", "Zara", "John Lewis", "Boots", "IKEA"],
}

# Spending abroad: (currency, merchants by category).
TRIP_DESTINATIONS = [
    ("EUR", {"Food": ["Carrefour", "Boulangerie Paul", "Café de Flore"],
             "Transport": ["RATP Metro", "SNCF"], "Travel": ["Hotel Ibis Paris"]}),
    ("USD", {"Food": ["Starbucks", "Whole Foods", "Shake Shack"],
             "Transport": ["NYC Subway", "Lyft"], "Travel": ["Marriott New York"]}),
    ("JPY", {"Food": ["FamilyMart", "Ichiran Ramen", "7-Eleven Japan"],
             "Transport": ["JR East", "Tokyo Metro"], "Travel": ["APA Hotel Tokyo"]}),
    ("CHF", {"Food": ["Migros", "Coop Zurich"], "Transport": ["SBB"],
             "Travel": ["Hotel Zurich"]}),
]


@dataclass(frozen=True)
class Archetype:
    name: str
    description: str
    # category: (mean amount in GBP, purchases per month); Rent and Utilities are monthly bills.
    spending: dict[str, tuple[float, float]]
    trips_per_year: float
    weekend_share: float  # share of discretionary purchases made on a weekend


ARCHETYPES = [
    Archetype(
        "Student saver",
        "Low, steady spending: groceries, buses and a few subscriptions.",
        {"Rent": (520, 1), "Utilities": (25, 1), "Food": (14, 10), "Transport": (4, 10),
         "Entertainment": (10, 2), "Shopping": (18, 1)},
        trips_per_year=0.3, weekend_share=0.35,
    ),
    Archetype(
        "Foodie",
        "Eating out and takeaways take a big share of the month.",
        {"Rent": (850, 1), "Utilities": (60, 2), "Food": (24, 26), "Transport": (6, 8),
         "Entertainment": (18, 3), "Shopping": (35, 2)},
        trips_per_year=1, weekend_share=0.5,
    ),
    Archetype(
        "Commuter",
        "Daily travel to work is a major cost; the rest is routine.",
        {"Rent": (900, 1), "Utilities": (70, 2), "Food": (15, 12), "Transport": (14, 24),
         "Entertainment": (12, 2), "Shopping": (30, 2)},
        trips_per_year=0.5, weekend_share=0.25,
    ),
    Archetype(
        "Shopper",
        "Frequent online and high-street shopping.",
        {"Rent": (800, 1), "Utilities": (55, 2), "Food": (15, 10), "Transport": (5, 6),
         "Entertainment": (15, 2), "Shopping": (45, 12)},
        trips_per_year=0.8, weekend_share=0.55,
    ),
    Archetype(
        "Globetrotter",
        "Regular trips abroad; much of the spending is in other currencies.",
        {"Rent": (750, 1), "Utilities": (50, 2), "Food": (16, 10), "Transport": (6, 6),
         "Travel": (120, 2), "Entertainment": (14, 2), "Shopping": (25, 2)},
        trips_per_year=6, weekend_share=0.45,
    ),
    Archetype(
        "Homebody",
        "High fixed costs at home, little going out.",
        {"Rent": (1300, 1), "Utilities": (95, 4), "Food": (40, 8), "Transport": (5, 3),
         "Entertainment": (11, 3), "Shopping": (30, 2)},
        trips_per_year=0.2, weekend_share=0.3,
    ),
]
ARCHETYPE_BY_NAME = {a.name: a for a in ARCHETYPES}

HOME_CURRENCIES = ["GBP", "GBP", "GBP", "EUR", "USD", "INR"]
ANOMALY_RATE = 0.004  # chance per purchase of a one-off big spend


def convert(amount_gbp: float, currency: str) -> Decimal:
    """GBP -> currency at the reference rate, rounded to the currency's decimals."""
    return round_money(Decimal(str(amount_gbp * REFERENCE_RATES[currency])), currency)


def _month_starts(end: date, months: int) -> list[date]:
    starts, year, month = [], end.year, end.month
    for _ in range(months):
        month -= 1
        if month == 0:
            year, month = year - 1, 12
        starts.append(date(year, month, 1))
    return sorted(starts)


def _random_day(rng: np.random.Generator, start: date, weekend_share: float) -> date:
    days = [start + timedelta(days=i) for i in range(28)]
    weekend = [d for d in days if d.weekday() >= 5]
    weekday = [d for d in days if d.weekday() < 5]
    pool = weekend if rng.random() < weekend_share else weekday
    return pool[rng.integers(len(pool))]


def _record(user_id, archetype, day, category, note, currency, amount, home, is_anomaly=False):
    base = convert(float(amount) / REFERENCE_RATES[currency], home)
    return {
        "user_id": user_id, "archetype": archetype, "expense_date": day, "category": category,
        "note": note, "currency": currency, "amount": amount, "base_currency": home,
        "base_amount": max(base, round_money(Decimal("0.01"), home)), "is_anomaly": is_anomaly,
    }


def generate_user(
    user_id: int,
    archetype: Archetype,
    months: int = 12,
    seed: int = 0,
    home_currency: str | None = None,
    end: date = date(2026, 12, 1),
) -> list[dict]:
    """One person's expenses for the `months` full months before `end`."""
    rng = np.random.default_rng([seed, user_id])
    home = home_currency or HOME_CURRENCIES[rng.integers(len(HOME_CURRENCIES))]
    level = rng.lognormal(0, 0.15)  # some people spend a bit more than others
    rows = []
    for start in _month_starts(end, months):
        for category, (mean, per_month) in archetype.spending.items():
            fixed = category in ("Rent", "Utilities")
            count = int(per_month) if fixed else rng.poisson(per_month)
            for _ in range(count):
                day = start + timedelta(days=int(rng.integers(28))) if fixed else _random_day(
                    rng, start, archetype.weekend_share
                )
                spread = 0.05 if fixed else 0.45
                amount_gbp = mean * level * rng.lognormal(-spread**2 / 2, spread)
                is_anomaly = not fixed and rng.random() < ANOMALY_RATE
                if is_anomaly:
                    amount_gbp *= rng.uniform(6, 15)
                merchants = MERCHANTS[category]
                note = merchants[rng.integers(len(merchants))]
                rows.append(_record(user_id, archetype.name, day, category, note, home,
                                    convert(amount_gbp, home), home, is_anomaly))
        if rng.random() < archetype.trips_per_year / 12:
            rows.extend(_trip(rng, user_id, archetype.name, start, home))
    rows.sort(key=lambda r: (r["expense_date"], r["note"]))
    return rows


def _trip(rng, user_id, archetype, start, home) -> list[dict]:
    options = [t for t in TRIP_DESTINATIONS if t[0] != home]
    currency, places = options[rng.integers(len(options))]
    first = start + timedelta(days=int(rng.integers(20)))
    rows = []
    for offset in range(int(rng.integers(2, 6))):
        for category, merchants in places.items():
            if category == "Travel" and offset > 0:
                continue  # one hotel bill per trip
            mean = {"Food": 18, "Transport": 6, "Travel": 160}[category]
            amount_gbp = mean * rng.lognormal(-0.08, 0.4)
            note = merchants[rng.integers(len(merchants))]
            rows.append(_record(user_id, archetype, first + timedelta(days=offset), category,
                                note, currency, convert(amount_gbp, currency), home))
    return rows


_CITIES = ["LONDON", "MANCHESTER", "LEEDS", "BRISTOL", "GLASGOW", "ONLINE"]


def bank_style(note: str, rng: np.random.Generator) -> str:
    """Rewrite a merchant name the way bank statements show it.

    "Sainsbury's" -> "SAINSBURYS S/MKT 2041 LEEDS", "Amazon" -> "CARD PAYMENT TO AMAZON".
    Used to evaluate the categoriser on realistic, messy notes.
    """
    text = note.upper().replace("'", "")
    style = rng.integers(5)
    if style == 0:
        text = f"{text} {rng.integers(1000, 9999)} {_CITIES[rng.integers(len(_CITIES))]}"
    elif style == 1:
        text = f"CARD PAYMENT TO {text}"
    elif style == 2:
        text = text.replace(" ", "")[:14]  # joined up and cut short
    elif style == 3:
        text = f"{text}*{rng.integers(100000, 999999)}"
    return text


def generate_population(users: int = 300, months: int = 12, seed: int = 42) -> list[dict]:
    """Expenses for `users` people, archetypes assigned in turn so each is well represented."""
    rows = []
    for user_id in range(users):
        archetype = ARCHETYPES[user_id % len(ARCHETYPES)]
        rows.extend(generate_user(user_id, archetype, months, seed))
    return rows
