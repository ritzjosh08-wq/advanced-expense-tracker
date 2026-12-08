"""Small, dependency-free machine-learning helpers.

* ``forecast_next_month`` - least-squares trend over recent full months.
* ``find_anomalies`` - robust z-score (median / MAD) per category.

Everything is plain Python so it runs anywhere and is easy to read; the data per
user is small enough that training on each request is fast.
"""

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from statistics import mean, median, pstdev

from app.currencies import DEFAULT_CURRENCY, format_money, round_money

# ---------- Forecast ----------


def month_key(d: date) -> str:
    return f"{d.year}-{d.month:02d}"


def add_months(month: str, n: int) -> str:
    year, mon = (int(p) for p in month.split("-"))
    index = year * 12 + (mon - 1) + n
    return f"{index // 12}-{index % 12 + 1:02d}"


def months_between(start: str, end: str) -> list[str]:
    months, current = [], start
    while current <= end:
        months.append(current)
        current = add_months(current, 1)
    return months


FORECAST_WINDOW = 6  # full months used for the trend


def forecast_next_month(monthly: list[dict], today: date) -> dict:
    """Predict next calendar month's spending from complete past months.

    ``monthly`` is the output of crud.get_monthly_totals: [{month, total, count}].

    The current month is still in progress, so it is excluded from the fit; the
    trend is extrapolated two steps (through this month to next month).
    """
    by_month = {row["month"]: row for row in monthly}
    current = month_key(today)
    target = add_months(current, 1)
    past = sorted(m for m in by_month if m < current)

    history: list[dict] = []
    if past:
        # Months with no expenses between the first and last count as zero.
        months = months_between(past[0], add_months(current, -1))[-FORECAST_WINDOW:]
        empty = {"total": Decimal("0"), "count": 0}
        history = [{"month": m, **{k: by_month.get(m, empty)[k] for k in empty}} for m in months]

    values = [float(row["total"]) for row in history]
    current_spent = by_month.get(current, {}).get("total", Decimal("0"))

    if not values:
        predicted, method = None, "none"
    elif len(values) < 3:
        predicted, method = mean(values), "average"
    else:
        xs = list(range(len(values)))
        x_bar, y_bar = mean(xs), mean(values)
        slope = sum((x - x_bar) * (y - y_bar) for x, y in zip(xs, values)) / sum(
            (x - x_bar) ** 2 for x in xs
        )
        intercept = y_bar - slope * x_bar
        # Next month is two steps after the last full month.
        predicted, method = max(0.0, intercept + slope * (len(values) + 1)), "trend"

    return {
        "month": target,
        "predicted": None if predicted is None else Decimal(str(round(predicted, 2))),
        "method": method,
        "based_on_months": len(values),
        "current_month": current,
        "current_month_spent": current_spent,
        "history": history,
    }


# ---------- Anomalies ----------

MIN_HISTORY = 5  # expenses needed in a category before judging what is unusual
Z_THRESHOLD = 3.5  # the usual cut-off for the modified z-score
MIN_RATIO = 1.5  # and at least this many times the typical amount


@dataclass
class AnomalyResult:
    expense_id: int
    typical: Decimal
    ratio: float
    score: float
    reason: str


def find_anomalies(expenses: list[tuple[int, str, Decimal]]) -> list[AnomalyResult]:
    """Flag unusually large expenses, judged against the same category.

    ``expenses`` is (id, category, amount). Uses the modified z-score
    0.6745 * (x - median) / MAD, which a few big outliers cannot skew the way
    they skew the mean and standard deviation.
    """
    by_category: dict[str, list[tuple[int, float]]] = defaultdict(list)
    for expense_id, category, amount in expenses:
        by_category[category].append((expense_id, float(amount)))

    results = []
    for category, items in by_category.items():
        if len(items) < MIN_HISTORY:
            continue
        amounts = [a for _, a in items]
        med = median(amounts)
        mad = median(abs(a - med) for a in amounts)
        spread = pstdev(amounts)

        for expense_id, amount in items:
            if med <= 0 or amount <= med:
                continue
            ratio = amount / med
            if mad > 0:
                score = 0.6745 * (amount - med) / mad
                unusual = score >= Z_THRESHOLD and ratio >= MIN_RATIO
            elif spread > 0:
                # Most amounts are identical (e.g. rent), so MAD is 0: any amount well
                # above that usual value stands out.
                score = (amount - med) / spread
                unusual = ratio >= MIN_RATIO
            else:
                continue
            if unusual:
                results.append(
                    AnomalyResult(
                        expense_id=expense_id,
                        typical=Decimal(str(round(med, 2))),
                        ratio=round(ratio, 1),
                        score=round(score, 1),
                        reason=f"{ratio:.1f}× your typical {category} expense",
                    )
                )
    results.sort(key=lambda r: -r.score)
    return results



# ---------- Savings plan ----------

# Fixed costs: never suggested as places to cut back.
ESSENTIAL_CATEGORIES = {
    "rent", "mortgage", "utilities", "bills", "council tax", "insurance", "tuition",
    "fees", "loan", "debt", "childcare", "health", "medical",
}
# Day-to-day choices where a small trim is realistic.
DISCRETIONARY_CATEGORIES = {
    "entertainment", "shopping", "coffee", "eating out", "takeaway", "subscriptions",
    "gifts", "hobbies", "games", "clothes", "drinks", "other",
}
TRIM_SHARE = Decimal("0.10")  # suggest trimming discretionary spending by 10%
OVERSPEND_MARGIN = Decimal("1.05")  # "recent" must beat "typical" by 5% to count
MAX_OPPORTUNITIES = 5


def savings_plan(
    category_months: dict[str, dict[str, Decimal]],
    forecast: dict,
    income: Decimal | None,
    today: date,
    currency: str = DEFAULT_CURRENCY,
) -> dict:
    """How much the user can save next month, and where they could cut back.

    * can_save = income - forecast spending for next month
    * opportunities: per category, compare the last two full months with the usual
      month (median of up to 6). Overspending against the usual is the first saving;
      otherwise discretionary categories get a 10% trim. Essentials are left alone.
    """
    current = month_key(today)
    window = months_between(add_months(current, -FORECAST_WINDOW), add_months(current, -1))

    def _money(value) -> Decimal:
        return round_money(Decimal(str(value)), currency)

    def _text(value) -> str:
        return format_money(Decimal(str(value)), currency)

    opportunities = []
    for category, by_month in category_months.items():
        if category.lower() in ESSENTIAL_CATEGORIES:
            continue
        seen = [m for m in window if m in by_month]
        if len(seen) < 2:
            continue
        months = [m for m in window if m >= seen[0]]
        totals = [Decimal(by_month.get(m, 0)) for m in months]
        typical = Decimal(str(median(totals)))
        recent = sum(totals[-2:], Decimal("0")) / 2

        if typical > 0 and recent > typical * OVERSPEND_MARGIN:
            saving = recent - typical
            limit = typical
            reason = (
                f"You've spent {_text(recent)} a month on {category} lately, "
                f"against a usual {_text(typical)}. Getting back to usual saves the difference."
            )
        elif category.lower() in DISCRETIONARY_CATEGORIES and typical > 0:
            saving = typical * TRIM_SHARE
            limit = typical - saving
            reason = f"Trimming {category} by 10% is a small change that adds up."
        else:
            continue
        if saving < 1:
            continue
        opportunities.append(
            {
                "category": category,
                "typical": _money(typical),
                "recent": _money(recent),
                "suggested_limit": _money(limit),
                "saving": _money(saving),
                "reason": reason,
            }
        )
    opportunities.sort(key=lambda o: -o["saving"])
    opportunities = opportunities[:MAX_OPPORTUNITIES]
    extra = _money(sum((o["saving"] for o in opportunities), Decimal("0")))

    expected = forecast.get("predicted")
    can_save = target = rate = None
    if expected is None:
        message = "Add at least one full month of expenses to get a savings plan."
    elif income is None:
        message = "Enter your monthly income to see how much you can save."
    else:
        can_save = _money(Decimal(income) - Decimal(expected))
        target = _money(can_save + extra)
        rate = round(float(target / Decimal(income) * 100), 1) if income > 0 else None
        if can_save < 0:
            message = (
                f"At your usual pace you'd spend {_text(-can_save)} more than you earn next month. "
                "The cut-backs below close that gap."
            )
        else:
            message = f"At your usual pace you'll have {_text(can_save)} left over next month."

    return {
        "month": forecast["month"],
        "income": income,
        "expected_spending": expected,
        "can_save": can_save,
        "savings_rate": rate,
        "opportunities": opportunities,
        "extra_savings": extra,
        "target": target,
        "based_on_months": forecast.get("based_on_months", 0),
        "message": message,
    }
