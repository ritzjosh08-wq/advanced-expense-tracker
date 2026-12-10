"""Unusual expenses: an IsolationForest finds candidates, plain rules decide what to show.

Each expense becomes a few numbers:
* how large it is (log of the base-currency amount),
* how it compares with the usual amount in its category (log of amount / category median),
* its robust z-score in the category (median and MAD, which outliers cannot skew),
* how familiar the merchant is (log of how often the same note appears),
* whether it was paid in another currency.

An IsolationForest learns what the user's normal spending looks like and scores how easily
each expense is isolated from the rest. With fewer than 30 expenses the forest has too
little to learn from, and app.ml's robust z-score rule picks the candidates instead.

A candidate is only shown when all of these hold, because the dashboard asks "what was
unusually large that I didn't plan for?":
* its category isn't an essential, fixed cost (rent, bills, phone, subscriptions,
  education, insurance, loans; DEFAULT_ESSENTIAL, which each user can edit),
* the user hasn't marked it (or its merchant or category) as expected,
* it isn't a recurring payment: the same merchant charging a similar amount (within 15%)
  at a weekly, fortnightly or monthly rhythm, at least twice,
* there is enough history to judge it: at least 5 other expenses in the category,
  spread over 60 days or more,
* it is at least 1.5x the usual amount, compared with the same merchant first (when there
  are 3 or more earlier payments to it), else with the same category.
"""

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from statistics import median

import numpy as np
from sklearn.ensemble import IsolationForest

from app import ml
from app.currencies import format_money

MIN_EXPENSES = 30
MIN_CATEGORY_HISTORY = ml.MIN_HISTORY  # 5 other expenses in the category
MIN_HISTORY_DAYS = 60  # ...spread over at least this many days
MIN_MERCHANT_HISTORY = 3  # earlier payments to a merchant before it is the yardstick
MIN_RATIO = ml.MIN_RATIO  # 1.5
RECURRING_TOLERANCE = 0.15  # "a similar amount": within 15%
# Gaps (days) between payments that make them recurring: weekly, fortnightly, monthly.
RECURRING_GAPS = ((6, 8), (13, 15), (26, 35))
CONTAMINATION = 0.01  # share of expenses the forest may call outliers (see the notebook)
TREES = 200

# Fixed or essential costs: never shown as unusual unless the user takes them off the list.
DEFAULT_ESSENTIAL = ["Rent", "Mortgage", "Bills", "Phone", "Subscriptions", "Education",
                     "Insurance", "Loans"]


@dataclass
class Item:
    expense_id: int
    category: str
    amount: Decimal  # base currency
    note: str | None = None
    currency: str | None = None
    base_currency: str | None = None
    expense_date: date | None = None
    expected: bool = False  # marked as expected, or matched by one of the user's rules


@dataclass
class Finding:
    expense_id: int
    typical: Decimal
    ratio: float
    score: float
    reason: str
    reasons: list[str] = field(default_factory=list)
    method: str = "isolation_forest"


def merchant_key(note: str | None) -> str:
    """'TESCO STORES 2041' and 'Tesco Stores 1187' count as the same merchant."""
    words = re.findall(r"[a-z&]+", (note or "").lower())
    return " ".join(words[:2])


def essential_set(essential: list[str] | None) -> set[str]:
    return {c.strip().lower() for c in (DEFAULT_ESSENTIAL if essential is None else essential)}


def _features(items: list[Item]) -> np.ndarray:
    by_category: dict[str, list[float]] = defaultdict(list)
    for item in items:
        by_category[item.category].append(float(item.amount))
    medians = {c: median(v) for c, v in by_category.items()}
    mads = {c: median(abs(a - medians[c]) for a in v) for c, v in by_category.items()}
    merchants = Counter(merchant_key(item.note) for item in items)

    rows = []
    for item in items:
        amount = float(item.amount)
        typical = medians[item.category]
        ratio = amount / typical if typical > 0 else 1.0
        mad = mads[item.category]
        z = 0.6745 * (amount - typical) / mad if mad > 0 else 0.0
        rows.append([
            math.log1p(amount),
            math.log(max(ratio, 1e-6)),
            max(min(z, 50.0), -50.0),
            math.log1p(merchants[merchant_key(item.note)]),
            1.0 if item.currency and item.currency != item.base_currency else 0.0,
        ])
    return np.array(rows)


def _candidates(items: list[Item]) -> tuple[dict[int, float], str]:
    """{expense id: score} of the expenses the model finds unusual, and the method used."""
    if len(items) < MIN_EXPENSES:
        found = ml.find_anomalies([(i.expense_id, i.category, i.amount) for i in items])
        return {r.expense_id: r.score for r in found}, "robust_z"
    features = _features(items)
    forest = IsolationForest(n_estimators=TREES, contamination=CONTAMINATION, random_state=0)
    outlier = forest.fit_predict(features) == -1
    scores = -forest.score_samples(features)  # higher = easier to isolate = more unusual
    return {
        item.expense_id: round(float(score), 3)
        for item, is_outlier, score in zip(items, outlier, scores)
        if is_outlier
    }, "isolation_forest"


def _enough_history(item: Item, same_category: list[Item]) -> bool:
    others = [i for i in same_category if i.expense_id != item.expense_id]
    if len(others) < MIN_CATEGORY_HISTORY:
        return False
    dates = [i.expense_date for i in same_category if i.expense_date is not None]
    if len(dates) < len(same_category):
        return True  # no dates to judge by (model tests); the count is enough
    return (max(dates) - min(dates)).days >= MIN_HISTORY_DAYS


def is_recurring(item: Item, same_merchant: list[Item]) -> bool:
    """The same merchant charging a similar amount on a weekly/fortnightly/monthly rhythm."""
    if item.expense_date is None or not merchant_key(item.note):
        return False
    amount = float(item.amount)
    dates = sorted({
        i.expense_date for i in same_merchant
        if i.expense_date is not None and abs(float(i.amount) - amount) <= RECURRING_TOLERANCE * amount
    })
    if len(dates) < 2:
        return False
    gap = median((b - a).days for a, b in zip(dates, dates[1:]))
    return any(low <= gap <= high for low, high in RECURRING_GAPS)


def _money(amount: float, code: str | None) -> str:
    value = Decimal(str(round(amount, 2)))
    if value >= 10:
        value = value.quantize(Decimal(1))
    if code is None:
        return f"{value:,}"
    text = format_money(value, code)
    return text[:-3] if text.endswith((".00", ",00")) and value >= 10 else text


def _reasons(item: Item, ratio: float, typical: float, by_merchant: bool,
             same_category: list[Item], merchant_count: int) -> list[str]:
    usual = _money(typical, item.base_currency)
    if by_merchant:
        name = " ".join((item.note or "").split())[:40]
        reasons = [f"{ratio:.1f}× your usual spend at {name} ({usual} avg)"]
    else:
        reasons = [f"{ratio:.1f}× your usual {item.category} spend ({usual} avg)"]
    if float(item.amount) >= max(float(i.amount) for i in same_category):
        reasons.append(f"Your largest {item.category} expense")
    if item.note and merchant_count == 1:
        reasons.append(f"The only payment to {item.note}")
    if item.currency and item.base_currency and item.currency != item.base_currency:
        reasons.append(f"Paid in {item.currency}")
    return reasons


def find(items: list[Item], essential: list[str] | None = None) -> list[Finding]:
    """Unusually large, unplanned expenses, most unusual first.

    `essential` is the user's list of essential categories (None: DEFAULT_ESSENTIAL).
    """
    if not items:
        return []
    skip = essential_set(essential)
    candidates, method = _candidates(items)

    by_category: dict[str, list[Item]] = defaultdict(list)
    by_merchant: dict[str, list[Item]] = defaultdict(list)
    for item in items:
        by_category[item.category].append(item)
        by_merchant[merchant_key(item.note)].append(item)

    findings = []
    for item in items:
        if item.expense_id not in candidates:
            continue
        if item.expected or item.category.strip().lower() in skip:
            continue
        same_category = by_category[item.category]
        if not _enough_history(item, same_category):
            continue
        key = merchant_key(item.note)
        same_merchant = by_merchant[key] if key else [item]
        if is_recurring(item, same_merchant):
            continue

        earlier_merchant = [float(i.amount) for i in same_merchant if i.expense_id != item.expense_id]
        use_merchant = bool(key) and len(earlier_merchant) >= MIN_MERCHANT_HISTORY
        baseline = earlier_merchant if use_merchant else [
            float(i.amount) for i in same_category if i.expense_id != item.expense_id
        ]
        typical = median(baseline)
        if typical <= 0:
            continue
        ratio = float(item.amount) / typical
        if ratio < MIN_RATIO:
            continue
        reasons = _reasons(item, ratio, typical, use_merchant, same_category, len(same_merchant))
        findings.append(
            Finding(
                expense_id=item.expense_id,
                typical=Decimal(str(round(typical, 2))),
                ratio=round(ratio, 1),
                score=candidates[item.expense_id],
                reason=reasons[0],
                reasons=reasons,
                method=method,
            )
        )
    findings.sort(key=lambda f: -f.score)
    return findings
