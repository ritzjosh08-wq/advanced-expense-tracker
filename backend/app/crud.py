import csv
import io
from datetime import date
from decimal import Decimal

from sqlalchemy import Select, extract, func, select
from sqlalchemy.orm import Session, selectinload

from app import schemas
from app.models import Category, Expense, User
from app.security import hash_password, verify_password


# ---------- Users ----------


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.lower()))


def create_user(db: Session, data: schemas.UserCreate) -> User:
    user = User(email=data.email.lower(), hashed_password=hash_password(data.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    user = get_user_by_email(db, email)
    if user is None or not verify_password(password, user.hashed_password):
        return None
    return user


# ---------- Categories ----------


def list_categories(db: Session) -> list[Category]:
    return list(db.scalars(select(Category).order_by(Category.name)))


def get_or_create_category(db: Session, name: str) -> Category:
    clean_name = name.strip().title()
    category = db.scalar(select(Category).where(Category.name == clean_name))
    if category is None:
        category = Category(name=clean_name)
        db.add(category)
    return category


# ---------- Expenses ----------


def _apply_filters(
    stmt: Select,
    user_id: int,
    category: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> Select:
    """Restrict a query on Expense to one user and the optional filters."""
    stmt = stmt.where(Expense.user_id == user_id)
    if category:
        stmt = stmt.where(
            Expense.category_id.in_(
                select(Category.id).where(Category.name == category.strip().title())
            )
        )
    if start_date:
        stmt = stmt.where(Expense.expense_date >= start_date)
    if end_date:
        stmt = stmt.where(Expense.expense_date <= end_date)
    return stmt


def list_expenses(
    db: Session,
    user_id: int,
    category: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> list[Expense]:
    stmt = _apply_filters(
        select(Expense).options(selectinload(Expense.category)),
        user_id,
        category,
        start_date,
        end_date,
    )
    stmt = stmt.order_by(Expense.expense_date.desc(), Expense.id.desc())
    return list(db.scalars(stmt))


def get_expense(db: Session, user_id: int, expense_id: int) -> Expense | None:
    return db.scalar(
        select(Expense).where(Expense.id == expense_id, Expense.user_id == user_id)
    )


def create_expense(db: Session, user_id: int, data: schemas.ExpenseCreate) -> Expense:
    category = get_or_create_category(db, data.category)
    expense = Expense(
        user_id=user_id,
        amount=data.amount,
        category=category,
        note=data.note,
        expense_date=data.expense_date or date.today(),
    )
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


def update_expense(
    db: Session, user_id: int, expense_id: int, data: schemas.ExpenseUpdate
) -> Expense | None:
    expense = get_expense(db, user_id, expense_id)
    if expense is None:
        return None

    changes = data.model_dump(exclude_unset=True)
    # amount, category and date are required columns: a null for them means "no change".
    # note is optional, so sending null clears it.
    changes = {k: v for k, v in changes.items() if v is not None or k == "note"}

    if "category" in changes:
        expense.category = get_or_create_category(db, changes.pop("category"))

    for field, value in changes.items():
        setattr(expense, field, value)

    db.commit()
    db.refresh(expense)
    return expense


def delete_expense(db: Session, user_id: int, expense_id: int) -> bool:
    expense = get_expense(db, user_id, expense_id)
    if expense is None:
        return False

    db.delete(expense)
    db.commit()
    return True


def export_expenses_csv(db: Session, user_id: int, **filters) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["date", "category", "amount", "note"])
    for expense in list_expenses(db, user_id, **filters):
        writer.writerow(
            [expense.expense_date.isoformat(), expense.category.name, expense.amount, expense.note or ""]
        )
    return output.getvalue()


# ---------- Stats ----------


def get_summary(db: Session, user_id: int, **filters) -> dict:
    total, count = db.execute(
        _apply_filters(
            select(func.coalesce(func.sum(Expense.amount), 0), func.count(Expense.id)),
            user_id,
            **filters,
        )
    ).one()
    average = round(Decimal(total) / count, 2) if count else Decimal("0")
    return {"total": total, "count": count, "average": average}


def get_totals_by_category(db: Session, user_id: int, **filters) -> list[dict]:
    stmt = (
        _apply_filters(
            select(Category.name, func.sum(Expense.amount), func.count(Expense.id))
            .select_from(Expense)
            .join(Expense.category),
            user_id,
            **filters,
        )
        .group_by(Category.name)
        .order_by(func.sum(Expense.amount).desc())
    )
    rows = db.execute(stmt).all()
    grand_total = sum(total for _, total, _ in rows)

    return [
        {
            "category": name,
            "total": total,
            "count": count,
            "percentage": round(float(total / grand_total * 100), 1) if grand_total else 0.0,
        }
        for name, total, count in rows
    ]


def get_monthly_totals(db: Session, user_id: int, **filters) -> list[dict]:
    year = extract("year", Expense.expense_date)
    month = extract("month", Expense.expense_date)
    stmt = (
        _apply_filters(
            select(year, month, func.sum(Expense.amount), func.count(Expense.id)),
            user_id,
            **filters,
        )
        .group_by(year, month)
        .order_by(year, month)
    )
    return [
        {"month": f"{int(y)}-{int(m):02d}", "total": total, "count": count}
        for y, m, total, count in db.execute(stmt).all()
    ]