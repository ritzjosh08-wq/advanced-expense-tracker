"""Watchlist and trades, and the holdings worked out from the trades (average-cost method).

Per-holding figures stay in the instrument's currency; the totals are converted to the
person's base currency at today's exchange rate.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import exchange, market_data
from app.models import Trade, User, WatchlistItem

ZERO = Decimal(0)
CENTS = Decimal("0.01")


class TradeRejected(ValueError):
    """The trade would leave a negative holding or mixes currencies; shown to the person."""


# ---------- Watchlist ----------


def watchlist(db: Session, user: User) -> list[WatchlistItem]:
    return list(db.scalars(
        select(WatchlistItem).where(WatchlistItem.user_id == user.id).order_by(WatchlistItem.added_at, WatchlistItem.id)
    ))


def add_to_watchlist(db: Session, user: User, symbol: str, name: str | None) -> WatchlistItem:
    item = WatchlistItem(user_id=user.id, symbol=symbol, name=name)
    db.add(item)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise TradeRejected(f"{symbol} is already on your watchlist.") from None
    db.refresh(item)
    return item


def remove_from_watchlist(db: Session, user: User, symbol: str) -> bool:
    item = db.scalar(select(WatchlistItem).where(WatchlistItem.user_id == user.id, WatchlistItem.symbol == symbol))
    if item is None:
        return False
    db.delete(item)
    db.commit()
    return True


# ---------- Trades ----------


def trades(db: Session, user: User) -> list[Trade]:
    return list(db.scalars(
        select(Trade).where(Trade.user_id == user.id).order_by(Trade.trade_date, Trade.id)
    ))


@dataclass
class Position:
    symbol: str
    currency: str
    name: str | None = None
    quantity: Decimal = ZERO
    cost: Decimal = ZERO  # what the shares still held cost, fees included
    realised: Decimal = ZERO
    last_price: Decimal = ZERO  # latest trade price, used when there's no quote
    trades: int = field(default=0)

    @property
    def average_cost(self) -> Decimal:
        return self.cost / self.quantity if self.quantity else ZERO


def positions(all_trades: list[Trade]) -> dict[str, Position]:
    """Replay trades in date order. Raises TradeRejected if a sale exceeds the shares held."""
    held: dict[str, Position] = {}
    for trade in sorted(all_trades, key=lambda t: (t.trade_date, t.id or 0)):
        position = held.setdefault(trade.symbol, Position(trade.symbol, trade.currency))
        if trade.currency != position.currency:
            raise TradeRejected(f"{trade.symbol} trades must all be in {position.currency}.")
        position.name = trade.name or position.name
        position.last_price = trade.price
        position.trades += 1
        if trade.side == "buy":
            position.quantity += trade.quantity
            position.cost += trade.quantity * trade.price + trade.fees
        else:
            if trade.quantity > position.quantity:
                raise TradeRejected(
                    f"You held {position.quantity.normalize():f} {trade.symbol} on "
                    f"{trade.trade_date.isoformat()}, fewer than the {trade.quantity.normalize():f} sold."
                )
            average = position.average_cost
            position.realised += (trade.price - average) * trade.quantity - trade.fees
            position.cost -= average * trade.quantity
            position.quantity -= trade.quantity
            if position.quantity == 0:
                position.cost = ZERO
    return held


def add_trade(db: Session, user: User, data) -> Trade:
    trade = Trade(user_id=user.id, **data.model_dump())
    positions([*trades(db, user), trade])  # raises before anything is saved
    db.add(trade)
    db.commit()
    db.refresh(trade)
    return trade


def delete_trade(db: Session, user: User, trade_id: int) -> bool:
    trade = db.get(Trade, trade_id)
    if trade is None or trade.user_id != user.id:
        return False
    positions([t for t in trades(db, user) if t.id != trade_id])  # e.g. removing a buy a sale relied on
    db.delete(trade)
    db.commit()
    return True


# ---------- Summary ----------


def _money(value: Decimal) -> Decimal:
    return value.quantize(CENTS)


def summary(db: Session, user: User, today: date | None = None) -> dict:
    today = today or date.today()
    base = user.base_currency
    held = positions(trades(db, user))
    open_positions = [p for p in held.values() if p.quantity > 0]

    live: dict[str, dict] = {}
    if open_positions and market_data.enabled():
        live = market_data.quotes(db, [p.symbol for p in open_positions])
    rates = exchange.get_rates(db, [(p.currency, base, today) for p in held.values()]) if held else {}

    holdings = []
    totals = defaultdict(lambda: ZERO)
    for position in open_positions:
        quote = live.get(position.symbol)
        price = Decimal(quote["price"]) if quote and quote.get("price") else position.last_price
        change = Decimal(quote["change"]) if quote and quote.get("change") else ZERO
        value = position.quantity * price
        unrealised = value - position.cost
        rate = rates[(position.currency, base, today)]
        holdings.append({
            "symbol": position.symbol,
            "name": (quote or {}).get("name") or position.name,
            "currency": position.currency,
            "quantity": position.quantity.normalize(),
            "average_cost": position.average_cost.quantize(Decimal("0.0001")),
            "price": price,
            "price_from_quote": bool(quote and quote.get("price")),
            "stale": bool(quote and quote.get("stale")),
            "market_value": _money(value),
            "cost": _money(position.cost),
            "unrealised": _money(unrealised),
            "unrealised_percent": (unrealised / position.cost * 100).quantize(CENTS) if position.cost else None,
            "realised": _money(position.realised),
            "day_change": _money(position.quantity * change),
            "market_value_base": _money(value * rate),
        })
        totals["value"] += value * rate
        totals["cost"] += position.cost * rate
        totals["unrealised"] += unrealised * rate
        totals["day_change"] += position.quantity * change * rate
    for position in held.values():
        totals["realised"] += position.realised * rates[(position.currency, base, today)]

    for holding in holdings:
        holding["allocation"] = (
            (holding["market_value_base"] / totals["value"] * 100).quantize(CENTS) if totals["value"] else ZERO
        )
    holdings.sort(key=lambda h: h["market_value_base"], reverse=True)
    previous = totals["value"] - totals["day_change"]
    return {
        "base_currency": base,
        "total_value": _money(totals["value"]),
        "total_cost": _money(totals["cost"]),
        "unrealised": _money(totals["unrealised"]),
        "unrealised_percent": (totals["unrealised"] / totals["cost"] * 100).quantize(CENTS) if totals["cost"] else None,
        "realised": _money(totals["realised"]),
        "day_change": _money(totals["day_change"]),
        "day_change_percent": (totals["day_change"] / previous * 100).quantize(CENTS) if previous else None,
        "holdings": holdings,
        "as_of": today,
    }
