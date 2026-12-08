from datetime import date, datetime
from decimal import Decimal

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class ExpenseCreate(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    category: str = Field(min_length=1, max_length=50)
    note: str | None = None
    expense_date: date | None = None


class ExpenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: Decimal
    note: str | None
    expense_date: date
    created_at: datetime
    category: CategoryOut


class ExpenseUpdate(BaseModel):
    amount: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    category: str | None = Field(default=None, min_length=1, max_length=50)
    note: str | None = None
    expense_date: date | None = None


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
    created_at: datetime


class UserUpdate(BaseModel):
    monthly_income: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)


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
    amount: Decimal = Field(gt=0, max_digits=10, decimal_places=2)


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
    amount: Decimal
    category: str
    note: str | None
    category_source: Literal["file", "predicted", "default"]


class SkippedRow(BaseModel):
    row: int
    reason: str


class ImportResult(BaseModel):
    dry_run: bool
    imported: int
    rows: list[ImportedRow]
    skipped: list[SkippedRow]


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
