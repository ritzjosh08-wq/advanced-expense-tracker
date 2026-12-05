from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import schemas
from app.models import Category, Expense

def list_categories(db: Session) -> list[Category]:
    return list(db.scalars(select(Category).order_by(Category.name)))


def get_or_create_category(db: Session, name: str) -> Category:
    clean_name = name.strip().title()
    category = db.scalar(select(Category).where(Category.name == clean_name))
    if category is None:
        category = Category(name=clean_name)
        db.add(category)
    return category


def list_expenses(
    db: Session,
    category: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> list[Expense]:
    stmt = select(Expense).options(selectinload(Expense.category))

    if category:
        stmt = stmt.join(Expense.category).where(Category.name == category.strip().title())
    if start_date:
        stmt = stmt.where(Expense.expense_date >= start_date)
    if end_date:
        stmt = stmt.where(Expense.expense_date <= end_date)

    stmt = stmt.order_by(Expense.expense_date.desc(), Expense.id.desc())
    return list(db.scalars(stmt))




def get_expense(db: Session, expense_id: int) -> Expense | None:
    return db.get(Expense, expense_id)

def create_expense(db: Session, data: schemas.ExpenseCreate) -> Expense:
    category = get_or_create_category(db, data.category)
    expense = Expense(
        amount=data.amount,
        category=category,
        note=data.note,
        expense_date=data.expense_date or date.today(),
    )
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense

def delete_expense(db: Session, expense_id: int) -> bool:
    expense = db.get(Expense, expense_id)
    if expense is None:
        return False

    db.delete(expense)
    db.commit()
    return True

def update_expense(db: Session, expense_id: int, data: schemas.ExpenseUpdate) -> Expense | None:
    expense = db.get(Expense, expense_id)
    if expense is None:
        return None

    changes = data.model_dump(exclude_unset=True, exclude_none=True)

    if "category" in changes:
        expense.category = get_or_create_category(db, changes.pop("category"))

    for field, value in changes.items():
        setattr(expense, field, value)

    db.commit()
    db.refresh(expense)
    return expense

