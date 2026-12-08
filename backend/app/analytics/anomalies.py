"""Unusual expenses with an IsolationForest, explained in plain words.

Each expense becomes a few numbers:
* how large it is (log of the base-currency amount),
* how it compares with the usual amount in its category (log of amount / category median),
* its robust z-score in the category (median and MAD, which outliers cannot skew),
* how familiar the merchant is (log of how often the same note appears),
* whether it was paid in another currency.

An IsolationForest learns what the user's normal spending looks like and scores how easily
each expense is isolated from the rest. Only expenses that the forest marks as outliers
*and* that are at least 1.5x the usual amount for their category are shown, because the
dashboard asks "what was unusually large?", not "what was unusual in any way?".

With fewer than 30 expenses the forest has too little to learn from, and app.ml's robust
z-score rule is used instead.
"""

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from statistics import median

import numpy as np
from sklearn.ensemble import IsolationForest

from app import ml

MIN_EXPENSES = 30
MIN_CATEGORY_HISTORY = ml.MIN_HISTORY  # 5
MIN_RATIO = ml.MIN_RATIO  # 1.5
CONTAMINATION = 0.01  # share of expenses the forest may call outliers (see the notebook)
TREES = 200


@dataclass
class Item:
    expense_id: int
    category: str
    amount: Decimal  # base currency
    note: str | None = None
    currency: str | None = None
    base_currency: str | None = None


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


def _features(items: list[Item]) -> tuple[np.ndarray, dict[str, float], list[float]]:
    by_category: dict[str, list[float]] = defaultdict(list)
    for item in items:
        by_category[item.category].append(float(item.amount))
    medians = {c: median(v) for c, v in by_category.items()}
    mads = {c: median(abs(a - medians[c]) for a in v) for c, v in by_category.items()}
    merchants = Counter(merchant_key(item.note) for item in items)

    rows, ratios = [], []
    for item in items:
        amount = float(item.amount)
        typical = medians[item.category]
        ratio = amount / typical if typical > 0 else 1.0
        mad = mads[item.category]
        z = 0.6745 * (amount - typical) / mad if mad > 0 else 0.0
        ratios.append(ratio)
        rows.append([
            math.log1p(amount),
            math.log(max(ratio, 1e-6)),
            max(min(z, 50.0), -50.0),
            math.log1p(merchants[merchant_key(item.note)]),
            1.0 if item.currency and item.currency != item.base_currency else 0.0,
        ])
    return np.array(rows), medians, ratios


def _reasons(item: Item, ratio: float, items: list[Item], merchants: Counter) -> list[str]:
    reasons = [f"{ratio:.1f}× your typical {item.category} expense"]
    largest = max(float(i.amount) for i in items if i.category == item.category)
    if float(item.amount) >= largest:
        reasons.append(f"Your largest {item.category} expense")
    if item.note and merchants[merchant_key(item.note)] == 1:
        reasons.append(f"The only payment to {item.note}")
    if item.currency and item.currency != item.base_currency:
        reasons.append(f"Paid in {item.currency}")
    return reasons


def find(items: list[Item]) -> list[Finding]:
    """Unusually large expenses, most unusual first."""
    if len(items) < MIN_EXPENSES:
        return [
            Finding(r.expense_id, r.typical, r.ratio, r.score, r.reason, [r.reason], "robust_z")
            for r in ml.find_anomalies([(i.expense_id, i.category, i.amount) for i in items])
        ]

    features, medians, ratios = _features(items)
    forest = IsolationForest(n_estimators=TREES, contamination=CONTAMINATION, random_state=0)
    outlier = forest.fit_predict(features) == -1
    scores = -forest.score_samples(features)  # higher = easier to isolate = more unusual
    category_sizes = Counter(item.category for item in items)
    merchants = Counter(merchant_key(item.note) for item in items)

    findings = []
    for item, is_outlier, score, ratio in zip(items, outlier, scores, ratios):
        if not is_outlier or ratio < MIN_RATIO:
            continue
        if category_sizes[item.category] < MIN_CATEGORY_HISTORY:
            continue
        reasons = _reasons(item, ratio, items, merchants)
        findings.append(
            Finding(
                expense_id=item.expense_id,
                typical=Decimal(str(round(medians[item.category], 2))),
                ratio=round(ratio, 1),
                score=round(float(score), 3),
                reason=reasons[0],
                reasons=reasons,
            )
        )
    findings.sort(key=lambda f: -f.score)
    return findings
