import csv
import io
import os
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import Select, extract, func, select
from sqlalchemy.orm import Session, selectinload

from app import importer, ml, schemas
from app.models import Budget, Category, Expense, PasswordResetToken, User
from app.security import hash_password, hash_reset_token, new_reset_token, verify_password


# ---------- Users ----------


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.lower()))


def get_demo_user(db: Session) -> User | None:
    """The shared demo account named by DEMO_EMAIL, or None when the demo is off."""
    demo_email = os.getenv("DEMO_EMAIL", "").strip()
    if not demo_email:
        return None
    return get_user_by_email(db, demo_email)


def create_user(db: Session, data: schemas.UserCreate) -> User:
    user = User(
        email=data.email.lower(),
        hashed_password=hash_password(data.password),
        title=data.title,
        first_name=data.first_name,
        last_name=data.last_name,
        occupation=data.occupation,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    user = get_user_by_email(db, email)
    if user is None or not verify_password(password, user.hashed_password):
        return None
    return user


# ---------- Password reset ----------

RESET_TOKEN_LIFETIME = timedelta(minutes=30)
RESET_RESEND_INTERVAL = timedelta(seconds=60)  # one email per minute per account


def create_password_reset(db: Session, user: User) -> str | None:
    """Create a reset token for the user; returns the raw token for the email link.

    Returns None when a link was already sent in the last minute, so the endpoint
    cannot be used to flood someone's inbox.
    """
    now = datetime.now(UTC)
    recent = db.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.created_at > now - RESET_RESEND_INTERVAL,
        )
    )
    if recent is not None:
        return None

    token, token_hash = new_reset_token()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            created_at=now,
            expires_at=now + RESET_TOKEN_LIFETIME,
        )
    )
    db.commit()
    return token


def reset_password(db: Session, token: str, new_password: str) -> User | None:
    """Set a new password if the token is valid, unused and unexpired."""
    now = datetime.now(UTC)
    reset = db.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == hash_reset_token(token),
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
    )
    if reset is None:
        return None

    user = db.get(User, reset.user_id)
    user.hashed_password = hash_password(new_password)
    user.password_changed_at = now
    # Using one link invalidates every other outstanding link for this account.
    for other in db.scalars(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None)
        )
    ):
        other.used_at = now
    db.commit()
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


# ---------- CSV import ----------

PREDICTION_THRESHOLD = 0.5  # below this the model's guess is not trusted
DEFAULT_CATEGORY = "Other"


def import_expenses(
    db: Session, user_id: int, raw: bytes, dry_run: bool, filename: str | None = None
) -> dict:
    """Parse a bank export (CSV, PDF, QIF, OFX) and create expenses; dry_run only previews.

    Rows already in the account (same date, amount and note) are skipped, so the
    same statement can be uploaded twice without creating duplicates.
    """
    parsed, skipped = importer.parse_file(raw, filename)
    model = train_classifier(db, user_id)

    existing = Counter(
        db.execute(
            select(Expense.expense_date, Expense.amount, Expense.note).where(
                Expense.user_id == user_id
            )
        ).all()
    )

    rows = []
    for item in parsed:
        key = (item.expense_date, item.amount, item.note)
        if existing[key] > 0:
            existing[key] -= 1
            skipped.append(importer.SkippedRow(item.row, "Already imported"))
            continue

        if item.category:
            category, source = item.category.strip().title(), "file"
        else:
            predicted, confidence = model.predict(item.note)
            if predicted and confidence >= PREDICTION_THRESHOLD:
                category, source = predicted, "predicted"
            else:
                category, source = DEFAULT_CATEGORY, "default"

        rows.append(
            {
                "row": item.row,
                "expense_date": item.expense_date,
                "amount": item.amount,
                "category": category,
                "note": item.note,
                "category_source": source,
            }
        )

    if not dry_run and rows:
        for row in rows:
            db.add(
                Expense(
                    user_id=user_id,
                    amount=row["amount"],
                    category=get_or_create_category(db, row["category"]),
                    note=row["note"],
                    expense_date=row["expense_date"],
                )
            )
            db.flush()  # so a new category is visible to the next row's lookup
        db.commit()

    skipped.sort(key=lambda s: s.row)
    return {
        "dry_run": dry_run,
        "imported": 0 if dry_run else len(rows),
        "rows": rows,
        "skipped": [{"row": s.row, "reason": s.reason} for s in skipped],
    }


# ---------- ML ----------

TRAINING_LIMIT = 2000  # most recent labelled expenses used to personalise the model


def train_classifier(db: Session, user_id: int) -> ml.CategoryClassifier:
    rows = db.execute(
        select(Expense.note, Category.name)
        .join(Expense.category)
        .where(Expense.user_id == user_id, Expense.note.is_not(None), Expense.note != "")
        .order_by(Expense.id.desc())
        .limit(TRAINING_LIMIT)
    ).all()
    return ml.CategoryClassifier.train([(note, name) for note, name in rows])


def get_category_month_totals(db: Session, user_id: int) -> dict[str, dict[str, Decimal]]:
    """{category: {"YYYY-MM": total}} for the user's expenses."""
    year = extract("year", Expense.expense_date)
    month = extract("month", Expense.expense_date)
    rows = db.execute(
        select(Category.name, year, month, func.sum(Expense.amount))
        .join(Expense.category)
        .where(Expense.user_id == user_id)
        .group_by(Category.name, year, month)
    ).all()
    result: dict[str, dict[str, Decimal]] = {}
    for name, y, m, total in rows:
        result.setdefault(name, {})[f"{int(y)}-{int(m):02d}"] = total
    return result


def update_user(db: Session, user: User, data: schemas.UserUpdate) -> User:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return user


# ---------- Budgets ----------

WARNING_THRESHOLD = 80  # percent of the limit at which a budget turns "warning"


def list_budgets(db: Session, user_id: int) -> list[Budget]:
    stmt = (
        select(Budget)
        .options(selectinload(Budget.category))
        .join(Budget.category)
        .where(Budget.user_id == user_id)
        .order_by(Category.name)
    )
    return list(db.scalars(stmt))


def set_budget(db: Session, user_id: int, data: schemas.BudgetIn) -> Budget:
    """Create the budget for a category, or replace its limit if one exists."""
    category = get_or_create_category(db, data.category)
    db.flush()
    budget = db.scalar(
        select(Budget).where(Budget.user_id == user_id, Budget.category_id == category.id)
    )
    if budget is None:
        budget = Budget(user_id=user_id, category=category, amount=data.amount)
        db.add(budget)
    else:
        budget.amount = data.amount
    db.commit()
    db.refresh(budget)
    return budget


def delete_budget(db: Session, user_id: int, budget_id: int) -> bool:
    budget = db.scalar(select(Budget).where(Budget.id == budget_id, Budget.user_id == user_id))
    if budget is None:
        return False
    db.delete(budget)
    db.commit()
    return True


def month_bounds(month: str) -> tuple[date, date]:
    """'2026-12' -> (2026-12-01, 2026-12-31)."""
    year, mon = (int(part) for part in month.split("-"))
    start = date(year, mon, 1)
    end = date(year + (mon == 12), mon % 12 + 1, 1)
    return start, date.fromordinal(end.toordinal() - 1)


def get_budget_report(db: Session, user_id: int, month: str) -> dict:
    start, end = month_bounds(month)
    spent_by_category = dict(
        db.execute(
            select(Expense.category_id, func.sum(Expense.amount))
            .where(
                Expense.user_id == user_id,
                Expense.expense_date >= start,
                Expense.expense_date <= end,
            )
            .group_by(Expense.category_id)
        ).all()
    )

    rows = []
    for budget in list_budgets(db, user_id):
        spent = Decimal(spent_by_category.get(budget.category_id, 0))
        percentage = round(float(spent / budget.amount * 100), 1)
        if spent > budget.amount:
            status = "over"
        elif percentage >= WARNING_THRESHOLD:
            status = "warning"
        else:
            status = "ok"
        rows.append(
            {
                "budget_id": budget.id,
                "category": budget.category.name,
                "limit": budget.amount,
                "spent": spent,
                "remaining": budget.amount - spent,
                "percentage": percentage,
                "status": status,
            }
        )
    # Most urgent first: over, then warning, then by how much of the limit is used.
    order = {"over": 0, "warning": 1, "ok": 2}
    rows.sort(key=lambda row: (order[row["status"]], -row["percentage"]))
    return {"month": month, "budgets": rows}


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