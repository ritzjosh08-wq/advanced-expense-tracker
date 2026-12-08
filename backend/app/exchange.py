"""Historical exchange rates, fetched from free public sources and cached in the database.

Rates are stored as "units of a currency per 1 euro" for each day, so one download per day
gives every currency pair: GBP -> JPY = (JPY per euro) / (GBP per euro).

Sources, tried in order (no API key needed):
1. fawazahmed0/currency-api (jsDelivr, with a Cloudflare mirror): 200+ currencies, daily
   from March 2024.
2. Frankfurter (European Central Bank reference rates): about 30 major currencies, back
   to 1999; on weekends and holidays it gives the last working day's rate.
"""

import json
import logging
import urllib.error
import urllib.request
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal, localcontext

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.currencies import is_supported
from app.models import ExchangeRate

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 8
MAX_PARALLEL_DOWNLOADS = 8
RATE_SIGNIFICANT_DIGITS = 12


class RateUnavailableError(Exception):
    """No source had a rate for this currency on this day."""


# ---------- Downloading ----------


def _sources(day: date) -> list[str]:
    stamp = day.isoformat()
    urls = [
        f"https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@{stamp}/v1/currencies/eur.json",
        f"https://{stamp}.currency-api.pages.dev/v1/currencies/eur.json",
    ]
    if day >= date.today():
        # Today's file is published during the day; until then "latest" is yesterday's.
        urls.append("https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/eur.json")
    urls.append(f"https://api.frankfurter.dev/v1/{stamp}?base=EUR")
    return urls


def _download(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "expense-tracker/2.0"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
        return json.loads(response.read(), parse_float=Decimal, parse_int=Decimal)


def _per_euro(payload: dict) -> dict[str, Decimal]:
    """Both sources' formats -> {"GBP": Decimal("0.85"), ...} for supported currencies."""
    table = payload.get("rates") or payload.get("eur") or {}
    rates = {code.upper(): Decimal(value) for code, value in table.items()}
    rates["EUR"] = Decimal(1)
    return {code: rate for code, rate in rates.items() if is_supported(code) and rate > 0}


def fetch_rates(day: date) -> dict[str, Decimal]:
    """Units of each currency per 1 euro on the day. Network call; tests replace it."""
    for url in _sources(day):
        try:
            rates = _per_euro(_download(url))
        except (urllib.error.URLError, TimeoutError, ValueError) as error:
            logger.info("Exchange rates for %s not available from %s: %s", day, url, error)
            continue
        if len(rates) > 1:
            return rates
    raise RateUnavailableError(f"Exchange rates for {day.isoformat()} are not available right now.")


# ---------- Cache ----------


def _effective_day(day: date) -> date:
    """Future dates use today's rate: nobody knows tomorrow's."""
    return min(day, date.today())


def _cached(db: Session, days: set[date]) -> dict[date, dict[str, Decimal]]:
    rows = db.execute(
        select(ExchangeRate.rate_date, ExchangeRate.currency, ExchangeRate.per_euro).where(
            ExchangeRate.rate_date.in_(days)
        )
    ).all()
    tables: dict[date, dict[str, Decimal]] = {}
    for rate_date, currency, per_euro in rows:
        tables.setdefault(rate_date, {})[currency] = per_euro
    return tables


def _store(db: Session, day: date, rates: dict[str, Decimal]) -> None:
    rows = [{"rate_date": day, "currency": code, "per_euro": rate} for code, rate in rates.items()]
    # Two requests may download the same day at once: the second insert is a no-op.
    db.execute(insert(ExchangeRate).values(rows).on_conflict_do_nothing())


def _fetch_or_none(day: date) -> dict[str, Decimal] | None:
    try:
        return fetch_rates(day)
    except RateUnavailableError:
        return None


def load_days(db: Session, days: Iterable[date]) -> dict[date, dict[str, Decimal]]:
    """Rate tables for the days, downloading (in parallel) the ones not cached yet."""
    wanted = {_effective_day(day) for day in days}
    tables = _cached(db, wanted)
    missing = sorted(wanted - tables.keys())
    if missing:
        with ThreadPoolExecutor(max_workers=MAX_PARALLEL_DOWNLOADS) as pool:
            downloaded = list(pool.map(_fetch_or_none, missing))
        for day, rates in zip(missing, downloaded, strict=True):
            if rates:
                _store(db, day, rates)  # runs straight away; committed with the request
                tables[day] = rates
    return tables


# ---------- Conversion ----------


def _cross_rate(table: dict[str, Decimal], source: str, target: str, day: date) -> Decimal:
    if source not in table or target not in table:
        missing = source if source not in table else target
        raise RateUnavailableError(
            f"No {missing} exchange rate is available for {day.isoformat()}. "
            "Enter the rate yourself, or try again later."
        )
    with localcontext() as context:
        context.prec = RATE_SIGNIFICANT_DIGITS
        return +(table[target] / table[source])


def get_rates(
    db: Session, conversions: Iterable[tuple[str, str, date]]
) -> dict[tuple[str, str, date], Decimal]:
    """Rates for many (from, to, day) conversions at once; 1 when the currencies match."""
    conversions = set(conversions)
    needed = {day for source, target, day in conversions if source != target}
    tables = load_days(db, needed) if needed else {}

    result = {}
    for source, target, day in conversions:
        if source == target:
            result[(source, target, day)] = Decimal(1)
            continue
        effective = _effective_day(day)
        if effective not in tables:
            raise RateUnavailableError(
                f"Exchange rates for {effective.isoformat()} are not available right now. "
                "Enter the rate yourself, or try again later."
            )
        result[(source, target, day)] = _cross_rate(tables[effective], source, target, effective)
    return result


def get_rate(db: Session, source: str, target: str, day: date) -> Decimal:
    """How many units of `target` one unit of `source` bought on the day."""
    return get_rates(db, [(source, target, day)])[(source, target, day)]
