from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Profile details asked for at registration. Nullable because accounts created
    # before these fields existed do not have them.
    title: Mapped[str | None] = mapped_column(String(10))
    first_name: Mapped[str | None] = mapped_column(String(50))
    last_name: Mapped[str | None] = mapped_column(String(50))
    occupation: Mapped[str | None] = mapped_column(String(20))
    # Take-home pay per month in the base currency; used for the savings plan.
    monthly_income: Mapped[Decimal | None] = mapped_column(Numeric)
    # Goes up whenever expenses, budgets, income or base currency change (see app.cache).
    data_version: Mapped[int] = mapped_column(server_default="0")
    # Every total, chart, budget and forecast is shown in this currency (ISO 4217 code).
    base_currency: Mapped[str] = mapped_column(String(3), server_default="GBP")
    # Login tokens issued before this moment are rejected (set on password reset).
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Categories never shown as unusual expenses (rent, bills...). NULL: the default list
    # in app.analytics.anomalies.DEFAULT_ESSENTIAL.
    essential_categories: Mapped[list[str] | None] = mapped_column(JSON)

    expenses: Mapped[list["Expense"]] = relationship(back_populates="user")
    budgets: Mapped[list["Budget"]] = relationship(back_populates="user")


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)

    expenses: Mapped[list["Expense"]] = relationship(back_populates="category")


class Expense(Base):
    __tablename__ = "expenses"
    # A bank transaction is stored once per user (NULL for manual and file imports).
    __table_args__ = (
        UniqueConstraint("user_id", "external_id", name="uq_expenses_user_external"),
        # Every list, stat and model reads one user's expenses, usually by date.
        Index("ix_expenses_user_date", "user_id", "expense_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # In the user's base currency, so totals can simply be summed. Numeric without a fixed
    # scale: each value is rounded to its own currency's decimals (0 for JPY, 3 for KWD).
    amount: Mapped[Decimal] = mapped_column(Numeric)
    # What was actually paid: original_amount in currency, converted with exchange_rate
    # (units of the base currency per unit of currency, on the expense date).
    original_amount: Mapped[Decimal] = mapped_column(Numeric)
    currency: Mapped[str] = mapped_column(String(3))
    exchange_rate: Mapped[Decimal] = mapped_column(Numeric)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    note: Mapped[str | None] = mapped_column(Text)
    expense_date: Mapped[date] = mapped_column(server_default=func.current_date())
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Where a synced expense came from, e.g. "plaid:<transaction id>".
    external_id: Mapped[str | None] = mapped_column(String(255))
    # The user said this expense is expected ("My rent"), so it is never shown as unusual.
    expected: Mapped[bool] = mapped_column(Boolean, server_default="false", default=False)
    expected_label: Mapped[str | None] = mapped_column(String(60))

    category: Mapped["Category"] = relationship(back_populates="expenses")
    user: Mapped["User"] = relationship(back_populates="expenses")


class Budget(Base):
    """A monthly spending limit for one category, owned by one user."""

    __tablename__ = "budgets"
    __table_args__ = (UniqueConstraint("user_id", "category_id", name="uq_budgets_user_category"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric)  # in the user's base currency

    category: Mapped["Category"] = relationship()
    user: Mapped["User"] = relationship(back_populates="budgets")


class ExchangeRate(Base):
    """Cached daily rate: units of `currency` per 1 euro on `rate_date`."""

    __tablename__ = "exchange_rates"

    rate_date: Mapped[date] = mapped_column(Date, primary_key=True)
    currency: Mapped[str] = mapped_column(String(3), primary_key=True)
    per_euro: Mapped[Decimal] = mapped_column(Numeric)


class PasswordResetToken(Base):
    """A single-use, short-lived link for resetting a forgotten password.

    Only a SHA-256 hash of the token is stored, so a leaked database cannot be
    used to reset anyone's password.
    """

    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BankConnection(Base):
    """A user's link to a bank through Plaid (an "Item" in Plaid's terms).

    The access token is encrypted (Fernet, key from TOKEN_ENCRYPTION_KEY) before it is
    stored, so a leaked database does not give access to anyone's bank.
    """

    __tablename__ = "bank_connections"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    provider: Mapped[str] = mapped_column(String(100))  # the bank's name, for display
    item_id: Mapped[str] = mapped_column(String(100))  # Plaid's id for the connection
    access_token: Mapped[str] = mapped_column(Text)  # encrypted
    sync_cursor: Mapped[str | None] = mapped_column(Text)  # where the next sync carries on
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# ---------- Markets ----------


class MarketCache(Base):
    """Provider answers kept for a while, so free-tier rate limits are rarely reached."""

    __tablename__ = "market_cache"

    key: Mapped[str] = mapped_column(String(200), primary_key=True)  # e.g. "quote:AAPL"
    payload: Mapped[dict] = mapped_column(JSON)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class WatchlistItem(Base):
    __tablename__ = "watchlist_items"
    __table_args__ = (UniqueConstraint("user_id", "symbol", name="uq_watchlist_user_symbol"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    symbol: Mapped[str] = mapped_column(String(40))
    name: Mapped[str | None] = mapped_column(String(200))
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Trade(Base):
    """One buy or sell; holdings and profit/loss are worked out from these."""

    __tablename__ = "trades"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    symbol: Mapped[str] = mapped_column(String(40))
    name: Mapped[str | None] = mapped_column(String(200))
    side: Mapped[str] = mapped_column(String(4))  # "buy" or "sell"
    quantity: Mapped[Decimal] = mapped_column(Numeric(20, 6))  # fractional shares allowed
    price: Mapped[Decimal] = mapped_column(Numeric(20, 6))  # per share, in `currency`
    fees: Mapped[Decimal] = mapped_column(Numeric(20, 6), server_default="0")
    currency: Mapped[str] = mapped_column(String(3))
    trade_date: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CategoryIcon(Base):
    """A user's own icon for a category: an emoji, or "lucide:<icon-name>"."""

    __tablename__ = "category_icons"
    __table_args__ = (UniqueConstraint("user_id", "category_id", name="uq_category_icons_user_category"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="CASCADE"))
    icon: Mapped[str] = mapped_column(String(48))


class ExpectedRule(Base):
    """"Always treat this merchant / category as expected" for one user.

    `kind` is "merchant" (value: app.analytics.anomalies.merchant_key of the description)
    or "category" (value: the category name, lower case).
    """

    __tablename__ = "expected_rules"
    __table_args__ = (UniqueConstraint("user_id", "kind", "value", name="uq_expected_rules_user_kind_value"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(10))
    value: Mapped[str] = mapped_column(String(80))
    label: Mapped[str | None] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
