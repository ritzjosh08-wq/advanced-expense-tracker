"""Next month's spending with 80% and 95% prediction intervals (statsmodels).

Candidate models, each fitted to complete months only (the current month is unfinished):
* trend   - least-squares line through the last 6 months (statsmodels OLS),
* average - the mean of the last 6 months (OLS on a constant),
* ets     - damped additive-trend exponential smoothing over up to 24 months (Holt), used
            once there are 10 months.

Next month is two steps past the last full month, so every model forecasts two steps ahead.
With enough history, a rolling-origin backtest replays the last few months: each model is
fitted on the data before a month and scored on the month two steps later. The model with
the lowest mean absolute error wins, and all are compared with a naive forecast (the last
full month again). The intervals come from statsmodels' prediction intervals for the
chosen model, so they widen when months vary a lot.
"""

import warnings
from datetime import date
from decimal import Decimal

import numpy as np
import pandas as pd
from statsmodels.regression.linear_model import OLS
from statsmodels.tools.tools import add_constant
from statsmodels.tsa.exponential_smoothing.ets import ETSModel

from app import ml

TREND_WINDOW = ml.FORECAST_WINDOW  # 6 months, as before
MAX_HISTORY = 24
ETS_MIN_MONTHS = 10
BACKTEST_MIN_MONTHS = 5
BACKTEST_POINTS = 6
HORIZON = 2
PREFERENCE = ["trend", "average", "ets"]  # tie-break: the simpler, earlier model wins


def full_months(monthly: list[dict], today: date) -> list[float]:
    """Totals for up to 24 complete months, oldest first; gaps count as zero."""
    by_month = {row["month"]: float(row["total"]) for row in monthly}
    current = ml.month_key(today)
    past = sorted(m for m in by_month if m < current)
    if not past:
        return []
    months = ml.months_between(past[0], ml.add_months(current, -1))[-MAX_HISTORY:]
    return [by_month.get(m, 0.0) for m in months]


# ---------- Models: each returns (point, (lo80, hi80), (lo95, hi95)) or None ----------


def _ols(y: np.ndarray, exog: np.ndarray, new: np.ndarray):
    if len(y) - exog.shape[1] < 1:
        return None  # no degrees of freedom left for an interval
    fit = OLS(y, exog).fit()
    prediction = fit.get_prediction(new)
    point = float(prediction.predicted_mean[0])
    intervals = []
    for alpha in (0.2, 0.05):
        frame = prediction.summary_frame(alpha=alpha)
        intervals.append((float(frame["obs_ci_lower"].iloc[0]), float(frame["obs_ci_upper"].iloc[0])))
    return point, intervals[0], intervals[1]


def trend_model(values: list[float]):
    y = np.array(values[-TREND_WINDOW:])
    if len(y) < 3:
        return None
    x = np.arange(len(y), dtype=float)
    # Two steps past the last full month: index len(y) is this month, len(y) + 1 is next.
    return _ols(y, add_constant(x), np.array([[1.0, len(y) + 1.0]]))


def average_model(values: list[float]):
    y = np.array(values[-TREND_WINDOW:])
    if len(y) < 2:
        return None
    return _ols(y, np.ones((len(y), 1)), np.array([[1.0]]))


def ets_model(values: list[float]):
    # A Series: statsmodels labels the prediction rows with its index.
    y = pd.Series(values[-MAX_HISTORY:], dtype=float)
    if len(y) < ETS_MIN_MONTHS or np.ptp(y.to_numpy()) == 0:
        return None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # convergence chatter on short series
        try:
            fit = ETSModel(y, error="add", trend="add", damped_trend=True).fit(disp=False)
            prediction = fit.get_prediction(start=len(y) + 1, end=len(y) + 1)
            intervals = []
            for alpha in (0.2, 0.05):
                frame = prediction.summary_frame(alpha=alpha)
                intervals.append((float(frame["pi_lower"].iloc[0]), float(frame["pi_upper"].iloc[0])))
        except (ValueError, np.linalg.LinAlgError):
            return None
    point = float(prediction.predicted_mean.iloc[0])
    return (point, intervals[0], intervals[1]) if np.isfinite(point) else None


MODELS = {"trend": trend_model, "average": average_model, "ets": ets_model}


# ---------- Backtest ----------


def _metrics(errors: list[tuple[float, float]]) -> dict:
    """Mean absolute error, and mean absolute percentage error over non-zero months."""
    mae = float(np.mean([abs(p - a) for p, a in errors]))
    percentages = [abs(p - a) / a for p, a in errors if a > 0]
    return {
        "mae": round(mae, 2),
        "mape": round(float(np.mean(percentages)) * 100, 1) if percentages else None,
    }


def backtest(values: list[float]) -> dict | None:
    """Replay up to the last 6 months: fit on the months before, forecast two steps ahead."""
    if len(values) < BACKTEST_MIN_MONTHS:
        return None
    first_origin = max(3, len(values) - HORIZON - BACKTEST_POINTS + 1)
    origins = list(range(first_origin, len(values) - HORIZON + 1))
    errors: dict[str, list[tuple[float, float]]] = {name: [] for name in [*MODELS, "naive"]}
    for origin in origins:
        train, actual = values[:origin], values[origin + HORIZON - 1]
        errors["naive"].append((train[-1], actual))
        for name, model in MODELS.items():
            result = model(train)
            if result is not None:
                errors[name].append((max(result[0], 0.0), actual))

    complete = [n for n in PREFERENCE if len(errors[n]) == len(origins)]
    scores = {name: _metrics(errors[name]) for name in [*complete, "naive"]}
    chosen = min(complete, key=lambda n: (scores[n]["mae"], PREFERENCE.index(n)))
    naive_mae = scores["naive"]["mae"]
    return {
        "months_tested": len(origins),
        "horizon": HORIZON,
        "chosen": chosen,
        "models": [{"method": name, **scores[name]} for name in [*complete, "naive"]],
        # Share of the naive forecast's error removed: 0.25 means 25% smaller errors.
        "skill": round(1 - scores[chosen]["mae"] / naive_mae, 2) if naive_mae > 0 else None,
    }


# ---------- Forecast ----------


def _money(value: float) -> Decimal:
    return Decimal(str(round(max(value, 0.0), 2)))


def forecast(monthly: list[dict], today: date) -> dict:
    """ml.forecast_next_month's answer, with intervals, the backtest and the model used."""
    result = ml.forecast_next_month(monthly, today)
    values = full_months(monthly, today)
    tested = backtest(values)
    if tested:
        method = tested["chosen"]
    elif len(values) >= 3:
        method = "trend"
    elif values:
        method = "average"
    else:
        return {**result, "interval_80": None, "interval_95": None, "backtest": None}

    fitted = MODELS[method](values)
    if fitted is None:  # e.g. one month of history: a plain mean without an interval
        return {**result, "interval_80": None, "interval_95": None, "backtest": tested}
    point, (lo80, hi80), (lo95, hi95) = fitted
    used = min(len(values), MAX_HISTORY if method == "ets" else TREND_WINDOW)
    return {
        **result,
        "predicted": _money(point),
        "method": method,
        "based_on_months": used,
        "interval_80": {"lower": _money(lo80), "upper": _money(hi80)},
        "interval_95": {"lower": _money(lo95), "upper": _money(hi95)},
        "backtest": tested,
    }
