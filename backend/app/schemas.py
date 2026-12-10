import re
from datetime import date, datetime
from decimal import Decimal

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.currencies import is_supported


def _known_currency(code: str) -> str:
    if not is_supported(code):
        raise ValueError(f"'{code}' is not a supported ISO 4217 currency code")
    return code


# "usd" -> "USD"; must be a currency in app.currencies.
CurrencyCode = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z]{3}$"),
    AfterValidator(_known_currency),
]
# Up to 4 decimals here; the currency's own limit (0 for JPY, 2 for GBP...) is checked in crud.
Money = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=4)]
Rate = Annotated[Decimal, Field(gt=0, max_digits=24, decimal_places=12)]


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


def _check_icon(value: str) -> str:
    """An emoji (a few characters, no letters, digits or markup) or "lucide:<icon-name>"."""
    value = value.strip()
    if re.fullmatch(r"lucide:[a-z0-9]+(-[a-z0-9]+)*", value) and len(value) <= 48:
        return value
    if 1 <= len(value) <= 16 and all(ord(ch) > 0x7F for ch in value):
        return value
    raise ValueError("Use an emoji or one of the offered icons")


class CategoryIconIn(BaseModel):
    icon: Annotated[str, AfterValidator(_check_icon)] | None  # null goes back to the default


class ExpenseCreate(BaseModel):
    amount: Money  # in `currency`
    category: str = Field(min_length=1, max_length=50)
    note: str | None = None
    expense_date: date | None = None
    currency: CurrencyCode | None = None  # default: the user's base currency
    # Base-currency units per unit of `currency`; looked up for the date when left out.
    exchange_rate: Rate | None = None


class ExpenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: Decimal  # in the user's base currency
    original_amount: Decimal
    currency: str
    exchange_rate: Decimal
    note: str | None
    expense_date: date
    created_at: datetime
    category: CategoryOut
    # "This is expected": set on the expense itself, or by one of the user's rules.
    expected: bool = False
    expected_label: str | None = None
    expected_scope: Literal["this", "merchant", "category"] | None = None


class ExpenseUpdate(BaseModel):
    amount: Money | None = None  # in `currency` (the expense's current one if not given)
    category: str | None = Field(default=None, min_length=1, max_length=50)
    note: str | None = None
    expense_date: date | None = None
    currency: CurrencyCode | None = None
    exchange_rate: Rate | None = None  # left out: looked up again if amount, currency or date change


class SummaryOut(BaseModel):
    total: Decimal
    count: int
    average: Decimal


class CategoryTotal(BaseModel):
    category: str
    total: Decimal
    count: int
    percentage: float


class MonthlyTotal(BaseModel):
    month: str
    total: Decimal
    count: int


Title = Literal["Mr", "Mrs", "Ms", "Miss", "Mx", "Dr", "Prof"]
Occupation = Literal["employee", "student"]
# Any characters are allowed (letters, numbers, symbols, spaces); only the length is checked.
Password = Annotated[str, Field(min_length=8, max_length=128)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


class UserCreate(BaseModel):
    title: Title
    first_name: Name
    last_name: Name
    occupation: Occupation
    email: EmailStr
    password: Password


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    title: str | None
    first_name: str | None
    last_name: str | None
    occupation: str | None
    monthly_income: Decimal | None
    base_currency: str
    created_at: datetime


class UserUpdate(BaseModel):
    monthly_income: Decimal | None = Field(default=None, ge=0, max_digits=18, decimal_places=4)
    # Changing it converts every expense (at its date's rate), budget and the income.
    base_currency: CurrencyCode | None = None


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    password: Password


class MessageOut(BaseModel):
    detail: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class DemoStatus(BaseModel):
    enabled: bool


# ---------- Budgets ----------


class BudgetIn(BaseModel):
    category: str = Field(min_length=1, max_length=50)
    amount: Money  # in the user's base currency


class BudgetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: Decimal
    category: CategoryOut


class BudgetStatus(BaseModel):
    budget_id: int
    category: str
    limit: Decimal
    spent: Decimal
    remaining: Decimal
    percentage: float
    status: Literal["ok", "warning", "over"]


class BudgetReport(BaseModel):
    month: str
    budgets: list[BudgetStatus]


# ---------- CSV import ----------


class ImportedRow(BaseModel):
    row: int
    expense_date: date
    amount: Decimal  # as in the file, in `currency`
    currency: str
    base_amount: Decimal  # converted at the rate on expense_date
    category: str
    note: str | None
    category_source: Literal["chosen", "file", "history", "merchant", "default"]


class SkippedRow(BaseModel):
    row: int
    reason: str


class ImportCategorySummary(BaseModel):
    category: str
    count: int
    total: Decimal  # in the user's base currency


class ImportResult(BaseModel):
    dry_run: bool
    imported: int
    total: Decimal  # all imported (or, for a preview, importable) rows, in the base currency
    summary: list[ImportCategorySummary]  # largest total first
    currency: str  # the file's currency
    currency_source: Literal["file", "chosen", "default"]  # found in it, picked, or base
    rows: list[ImportedRow]
    skipped: list[SkippedRow]


# ---------- Currencies ----------


class CurrencyOut(BaseModel):
    code: str
    name: str
    decimals: int


class RateOut(BaseModel):
    source: str
    target: str
    date: date
    rate: Decimal


# ---------- ML ----------


class Interval(BaseModel):
    lower: Decimal
    upper: Decimal


class BacktestScore(BaseModel):
    method: Literal["trend", "average", "ets", "naive"]
    mae: float
    mape: float | None


class Backtest(BaseModel):
    months_tested: int
    horizon: int
    chosen: Literal["trend", "average", "ets"]
    models: list[BacktestScore]
    skill: float | None


class Forecast(BaseModel):
    month: str
    predicted: Decimal | None
    method: Literal["none", "average", "trend", "ets"]
    based_on_months: int
    current_month: str
    current_month_spent: Decimal
    history: list[MonthlyTotal]
    interval_80: Interval | None = None
    interval_95: Interval | None = None
    backtest: Backtest | None = None


class Anomaly(BaseModel):
    expense: ExpenseOut
    typical: Decimal
    ratio: float
    score: float
    reason: str
    reasons: list[str]
    method: Literal["isolation_forest", "robust_z"]










class PersonaTrait(BaseModel):
    label: str
    you: str
    typical: str


class PersonaModelInfo(BaseModel):
    clusters: int
    population: int
    silhouette: float
    purity: float


class Persona(BaseModel):
    status: Literal["ok", "not_enough_data"]
    message: str | None = None
    persona: str | None = None
    description: str | None = None
    traits: list[PersonaTrait] = []
    model: PersonaModelInfo | None = None



class SavingOpportunity(BaseModel):
    category: str
    typical: Decimal
    recent: Decimal
    suggested_limit: Decimal
    saving: Decimal
    reason: str


class SavingsPlan(BaseModel):
    month: str
    income: Decimal | None
    expected_spending: Decimal | None
    can_save: Decimal | None
    savings_rate: float | None
    opportunities: list[SavingOpportunity]
    extra_savings: Decimal
    target: Decimal | None
    based_on_months: int
    message: str


# ---------- Ask your data ----------


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class AssistantQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    history: list[ChatTurn] = Field(default=[], max_length=10)


class ToolUse(BaseModel):
    name: str
    input: dict


class AssistantAnswer(BaseModel):
    answer: str
    tools_used: list[ToolUse]


class AssistantStatus(BaseModel):
    enabled: bool
    model: str | None
    hourly_limit: int


# ---------- Open Banking ----------


class BankConnectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    provider: str
    created_at: datetime
    last_synced_at: datetime | None


class BankingStatus(BaseModel):
    enabled: bool
    sandbox: bool
    connections: list[BankConnectionOut]


class BankLinkToken(BaseModel):
    link_token: str


class BankLinked(BaseModel):
    public_token: str = Field(min_length=1, max_length=500)
    institution: str | None = Field(default=None, max_length=200)  # display name from Link


class SyncResult(BaseModel):
    imported: int
    skipped_duplicates: int
    total: Decimal
    summary: list[ImportCategorySummary]
    still_loading: bool  # the bank is still sending its history; sync again shortly
    synced_at: datetime


# ---------- Markets ----------

Symbol = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9.\-^]{0,19}(:[A-Za-z0-9]{1,15})?$"),
]
MarketRange = Literal["1D", "1W", "1M", "6M", "1Y", "5Y"]


class MarketStatus(BaseModel):
    enabled: bool
    provider: str | None
    live: bool = False  # US prices are streaming in real time right now
    live_provider: str | None = None
    us_market_open: bool = False
    charts: bool = False  # price history is available (not on Finnhub's free plan)


class Quote(BaseModel):
    symbol: str
    name: str | None
    exchange: str | None
    currency: str
    price: Decimal | None
    change: Decimal | None
    percent_change: Decimal | None
    open: Decimal | None
    high: Decimal | None
    low: Decimal | None
    previous_close: Decimal | None
    volume: Decimal | None
    market_cap: Decimal | None
    is_market_open: bool
    as_of: str | None  # the provider's time for the price
    updated_at: datetime  # when this app fetched it
    stale: bool  # older than usual: the provider couldn't be reached


class MarketIndex(BaseModel):
    name: str
    symbol: str  # the ETF that stands in for the index
    tracks: str
    quote: Quote | None


class SymbolMatch(BaseModel):
    symbol: str
    name: str | None
    exchange: str | None
    country: str | None
    currency: str | None
    type: str | None


class PricePoint(BaseModel):
    time: str
    close: Decimal


class PriceHistory(BaseModel):
    symbol: str
    range: MarketRange
    points: list[PricePoint]
    updated_at: datetime
    stale: bool


class WatchlistIn(BaseModel):
    symbol: Symbol
    name: str | None = Field(default=None, max_length=200)


class WatchlistOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    name: str | None
    added_at: datetime
    quote: Quote | None = None


Shares = Annotated[Decimal, Field(gt=0, max_digits=20, decimal_places=6)]


class TradeIn(BaseModel):
    symbol: Symbol
    name: str | None = Field(default=None, max_length=200)
    side: Literal["buy", "sell"]
    quantity: Shares
    price: Shares  # per share, in `currency`
    fees: Annotated[Decimal, Field(ge=0, max_digits=20, decimal_places=6)] = Decimal(0)
    currency: CurrencyCode
    trade_date: date


class TradeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    name: str | None
    side: str
    quantity: Decimal
    price: Decimal
    fees: Decimal
    currency: str
    trade_date: date


class Holding(BaseModel):
    symbol: str
    name: str | None
    currency: str
    quantity: Decimal
    average_cost: Decimal
    price: Decimal
    price_from_quote: bool  # false: no quote, so the last trade price is used
    stale: bool
    market_value: Decimal  # in `currency`, like the per-share figures
    cost: Decimal
    unrealised: Decimal
    unrealised_percent: Decimal | None
    realised: Decimal
    day_change: Decimal
    market_value_base: Decimal
    allocation: Decimal  # percent of the portfolio's value


class Portfolio(BaseModel):
    base_currency: str
    total_value: Decimal  # all in base_currency
    total_cost: Decimal
    unrealised: Decimal
    unrealised_percent: Decimal | None
    realised: Decimal
    day_change: Decimal
    day_change_percent: Decimal | None
    holdings: list[Holding]
    as_of: date


# ---------- Dashboard ----------


class Dashboard(BaseModel):
    expenses: list[ExpenseOut]
    summary: SummaryOut
    by_category: list[CategoryTotal]
    all_time_by_category: list[CategoryTotal]
    monthly: list[MonthlyTotal]
    categories: list[CategoryOut]
    budget_report: BudgetReport
    alerts_report: BudgetReport  # this month, for the "close to budget" banner
    forecast: Forecast
    savings: SavingsPlan


# ---------- "This is expected" ----------

ExpectedScope = Literal["this", "merchant", "category"]
Label = Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)]


class ExpectedIn(BaseModel):
    """Mark an expense as expected: just this one, or always for its merchant or category."""

    label: Label | None = None
    scope: ExpectedScope = "this"


class ExpectedRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: Literal["merchant", "category"]
    value: str
    label: str | None
    created_at: datetime


class ExpectedResult(BaseModel):
    expense_id: int
    scope: ExpectedScope
    rule: ExpectedRuleOut | None = None


class ExpectedSettings(BaseModel):
    rules: list[ExpectedRuleOut]
    essential_categories: list[str]
    default_essential_categories: list[str]


class ExpectedSettingsUpdate(BaseModel):
    """Remove rules and/or replace the essential-category list (null: back to the default)."""

    remove_rule_ids: list[int] = Field(default_factory=list, max_length=500)
    essential_categories: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]] | None = Field(default=None, max_length=100)
    reset_essential_categories: bool = False

