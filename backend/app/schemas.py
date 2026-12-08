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
    category_source: Literal["file", "predicted", "default"]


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


class CategoryPrediction(BaseModel):
    category: str | None
    confidence: float
    alternatives: list[dict]


class Forecast(BaseModel):
    month: str
    predicted: Decimal | None
    method: Literal["none", "average", "trend"]
    based_on_months: int
    current_month: str
    current_month_spent: Decimal
    history: list[MonthlyTotal]


class Anomaly(BaseModel):
    expense: ExpenseOut
    typical: Decimal
    ratio: float
    score: float
    reason: str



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
