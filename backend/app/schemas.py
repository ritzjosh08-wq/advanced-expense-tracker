from datetime import date, datetime
from decimal import Decimal
from unicodedata import decimal 

from pydantic import BaseModel, ConfigDict, Field


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class ExpenseCreate(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    category: str = Field (min_length=1,max_length=50)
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




    
    
