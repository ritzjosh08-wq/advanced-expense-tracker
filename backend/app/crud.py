import csv
import io
import os
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import Select, delete, extract, func, select, update
from sqlalchemy.orm import Session, selectinload

from app import exchange, importer, merchants, ml, schemas
from app.currencies import check_places, quantum, round_money
from app.models import (
    BankConnection,
    Budget,
    Category,
    CategoryIcon,
    ExpectedRule,
    Expense,
    PasswordResetToken,
    Trade,
    User,
    WatchlistItem,
)
from app.security import hash_password, hash_reset_token, new_reset_token, verify_password


# ---------- Users ----------


def reset_user_data(db: Session, user: User) -> None:
    """TEMPORARY (testing): delete everything the user has created, but keep the account.

    Only reachable when ALLOW_DATA_RESET=true. Remove before going live for real.
    """
    for model in (Expense, Budget, Trade, WatchlistItem, CategoryIcon, BankConnection, ExpectedRule):
        db.execute(delete(model).where(model.user_id == user.id))
    # Bulk deletes skip the cache hook, so move the user's data version on by hand.
    db.execute(update(User).where(User.id == user.id).values(data_version=User.data_version + 1))
    db.commit()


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


# Checked against when the email is unknown, so every login runs exactly one Argon2
# verification and takes the same time whether or not the account exists.
_UNKNOWN_USER_HASH = hash_password("not a real password")


def authenticate_user(db: Session, email: str, password: str) -> User | None:
    user = get_user_by_email(db, email)
    if user is None:
        verify_password(password, _UNKNOWN_USER_HASH)
        return None
    return user if verify_password(password, user.hashed_password) else None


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


def get_category_icons(db: Session, user_id: int) -> dict[str, str]:
    """{category name: icon} for the categories the user has given their own icon."""
    rows = db.execute(
        select(Category.name, CategoryIcon.icon)
        .join(CategoryIcon, CategoryIcon.category_id == Category.id)
        .where(CategoryIcon.user_id == user_id)
    )
    return dict(rows.all())


def set_category_icon(db: Session, user_id: int, name: str, icon: str | None) -> bool:
    """Set (or, with None, clear) the user's icon for a category. False if no such category."""
    category = db.scalar(select(Category).where(func.lower(Category.name) == name.strip().lower()))
    if category is None:
        return False
    row = db.scalar(
        select(CategoryIcon).where(CategoryIcon.user_id == user_id, CategoryIcon.category_id == category.id)
    )
    if icon is None:
        if row is not None:
            db.delete(row)
    elif row is None:
        db.add(CategoryIcon(user_id=user_id, category_id=category.id, icon=icon))
    else:
        row.icon = icon
    db.commit()
    return True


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


# ---------- "This is expected" ----------


def expected_rule_kind(scope: str) -> str | None:
    return {"merchant": "merchant", "category": "category"}.get(scope)


def _rule_value(expense: Expense, kind: str) -> str:
    from app.analytics.anomalies import merchant_key

    return merchant_key(expense.note) if kind == "merchant" else expense.category.name.strip().lower()


def list_expected_rules(db: Session, user_id: int) -> list[ExpectedRule]:
    return list(db.scalars(
        select(ExpectedRule).where(ExpectedRule.user_id == user_id).order_by(ExpectedRule.created_at, ExpectedRule.id)
    ))


def mark_expected(
    db: Session, user: User, expense: Expense, scope: str, label: str | None
) -> ExpectedRule | None:
    """Mark one expense as expected, or add a rule for its merchant or category.

    Raises ValueError when a merchant rule is asked for an expense without a description.
    """
    label = label or None
    kind = expected_rule_kind(scope)
    if kind is None:
        expense.expected = True
        expense.expected_label = label
        db.commit()
        return None
    value = _rule_value(expense, kind)
    if not value:
        raise ValueError("This expense has no description to recognise its merchant by")
    rule = db.scalar(select(ExpectedRule).where(
        ExpectedRule.user_id == user.id, ExpectedRule.kind == kind, ExpectedRule.value == value
    ))
    if rule is None:
        rule = ExpectedRule(user_id=user.id, kind=kind, value=value, label=label)
        db.add(rule)
    elif label:
        rule.label = label
    db.commit()
    db.refresh(rule)
    return rule


def unmark_expected(db: Session, user: User, expense: Expense, scope: str) -> None:
    """Undo: clear the expense's own flag and/or the merchant or category rule it matches."""
    if scope in ("this", "all"):
        expense.expected = False
        expense.expected_label = None
    kinds = ["merchant", "category"] if scope == "all" else [k for k in [expected_rule_kind(scope)] if k]
    for kind in kinds:
        value = _rule_value(expense, kind)
        if value:
            for rule in db.scalars(select(ExpectedRule).where(
                ExpectedRule.user_id == user.id, ExpectedRule.kind == kind, ExpectedRule.value == value
            )):
                db.delete(rule)
    db.commit()


def update_expected_settings(db: Session, user: User, data: schemas.ExpectedSettingsUpdate) -> None:
    if data.remove_rule_ids:
        for rule in db.scalars(select(ExpectedRule).where(
            ExpectedRule.user_id == user.id, ExpectedRule.id.in_(data.remove_rule_ids)
        )):
            db.delete(rule)
    if data.reset_essential_categories:
        user.essential_categories = None
    elif data.essential_categories is not None:
        seen: dict[str, str] = {}
        for name in data.essential_categories:
            seen.setdefault(name.lower(), name)
        user.essential_categories = list(seen.values())
    db.commit()


def _to_base(amount: Decimal, rate: Decimal, base_currency: str) -> Decimal:
    """Convert to the base currency, never below its smallest unit (amounts must be > 0)."""
    return max(round_money(amount * rate, base_currency), quantum(base_currency))


def _set_money(
    db: Session,
    expense: Expense,
    base_currency: str,
    amount: Decimal,
    currency: str,
    rate: Decimal | None,
) -> None:
    """Fill in the original amount, currency, rate (looked up if not given) and base amount.

    Raises currencies.InvalidAmountError or exchange.RateUnavailableError.
    """
    original = check_places(amount, currency)
    if currency == base_currency:
        rate = Decimal(1)
    elif rate is None:
        with db.no_autoflush:  # the half-built expense must not be flushed yet
            rate = exchange.get_rate(db, currency, base_currency, expense.expense_date)
    expense.original_amount = original
    expense.currency = currency
    expense.exchange_rate = rate
    expense.amount = _to_base(original, rate, base_currency)


def create_expense(db: Session, user: User, data: schemas.ExpenseCreate) -> Expense:
    expense = Expense(
        user_id=user.id,
        category=get_or_create_category(db, data.category),
        note=data.note,
        expense_date=data.expense_date or date.today(),
    )
    currency = data.currency or user.base_currency
    _set_money(db, expense, user.base_currency, data.amount, currency, data.exchange_rate)
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


def update_expense(
    db: Session, user: User, expense_id: int, data: schemas.ExpenseUpdate
) -> Expense | None:
    expense = get_expense(db, user.id, expense_id)
    if expense is None:
        return None

    changes = data.model_dump(exclude_unset=True)
    # amount, category, date and currency are required: a null for them means "no change".
    # note is optional, so sending null clears it.
    changes = {k: v for k, v in changes.items() if v is not None or k == "note"}

    if "category" in changes:
        expense.category = get_or_create_category(db, changes.pop("category"))

    amount = changes.pop("amount", expense.original_amount)
    currency = changes.pop("currency", expense.currency)
    rate = changes.pop("exchange_rate", None)
    same_day = changes.get("expense_date", expense.expense_date) == expense.expense_date
    if rate is None and currency == expense.currency and same_day:
        rate = expense.exchange_rate  # same currency and day: keep the rate already used

    for field, value in changes.items():
        setattr(expense, field, value)
    _set_money(db, expense, user.base_currency, amount, currency, rate)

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
    # amount is in the base currency; the last two columns say what was actually paid.
    writer.writerow(["date", "category", "amount", "note", "original_amount", "original_currency"])
    for expense in list_expenses(db, user_id, **filters):
        writer.writerow(
            [
                expense.expense_date.isoformat(),
                expense.category.name,
                expense.amount,
                expense.note or "",
                expense.original_amount,
                expense.currency,
            ]
        )
    return output.getvalue()


# ---------- CSV import ----------

DEFAULT_CATEGORY = "Uncategorised"  # for rows without a category; the user sets it


def import_expenses(
    db: Session,
    user: User,
    raw: bytes,
    dry_run: bool,
    filename: str | None = None,
    currency: str | None = None,
    categories: dict[int, str] | None = None,
) -> dict:
    """Parse a bank export (CSV, PDF, QIF, OFX) and create expenses; dry_run only previews.

    Each row's category is the one the user chose in the preview (`categories`, by row
    number), else the file's category column, else the category the user gave the same
    merchant before, else the merchant keyword rules (app/merchants.py), else
    "Uncategorised".

    The file's currency is `currency` if given, else the one found in the file, else the
    user's base currency; a CSV currency column overrides it row by row. Each row is
    converted at the rate on its own date.

    Rows already in the account (same date, amount, currency and note) are skipped, so the
    same statement can be uploaded twice without creating duplicates.
    """
    parsed, skipped = importer.parse_file(raw, filename)
    detected = importer.detect_currency(raw, filename)
    if currency:
        file_currency, currency_source = currency, "chosen"
    elif detected:
        file_currency, currency_source = detected, "file"
    else:
        file_currency, currency_source = user.base_currency, "default"

    valid = []
    for item in parsed:
        item.currency = item.currency or file_currency
        try:
            item.amount = check_places(item.amount, item.currency)
        except ValueError as error:
            skipped.append(importer.SkippedRow(item.row, str(error)))
            continue
        valid.append(item)

    rates = exchange.get_rates(
        db, {(item.currency, user.base_currency, item.expense_date) for item in valid}
    )
    existing = Counter(
        db.execute(
            select(
                Expense.expense_date, Expense.original_amount, Expense.currency, Expense.note
            ).where(Expense.user_id == user.id)
        ).all()
    )

    # The category this user last gave each merchant (their own earlier choices win).
    remembered: dict[str, str] = {}
    history = db.execute(
        select(Expense.note, Category.name)
        .join(Expense.category)
        .where(Expense.user_id == user.id, Expense.note.is_not(None), Category.name != DEFAULT_CATEGORY)
        .order_by(Expense.expense_date, Expense.id)
    ).all()
    for note, name in history:
        if merchant := merchants.merchant_key(note):
            remembered[merchant] = name

    rows = []
    for item in valid:
        key = (item.expense_date, item.amount, item.currency, item.note)
        if existing[key] > 0:
            existing[key] -= 1
            skipped.append(importer.SkippedRow(item.row, "Already imported"))
            continue

        chosen = (categories or {}).get(item.row, "").strip()
        if chosen:
            category, source = chosen.title(), "chosen"
        elif item.category and item.category.strip():
            category, source = item.category.strip().title(), "file"
        elif remembered.get(merchants.merchant_key(item.note)):
            category, source = remembered[merchants.merchant_key(item.note)], "history"
        elif rule := merchants.category_for(item.note):
            category, source = rule, "merchant"
        else:
            category, source = DEFAULT_CATEGORY, "default"

        rate = rates[(item.currency, user.base_currency, item.expense_date)]
        rows.append(
            {
                "row": item.row,
                "expense_date": item.expense_date,
                "amount": item.amount,
                "currency": item.currency,
                "exchange_rate": rate,
                "base_amount": _to_base(item.amount, rate, user.base_currency),
                "category": category,
                "note": item.note,
                "category_source": source,
            }
        )

    if not dry_run and rows:
        for row in rows:
            db.add(
                Expense(
                    user_id=user.id,
                    amount=row["base_amount"],
                    original_amount=row["amount"],
                    currency=row["currency"],
                    exchange_rate=row["exchange_rate"],
                    category=get_or_create_category(db, row["category"]),
                    note=row["note"],
                    expense_date=row["expense_date"],
                )
            )
            db.flush()  # so a new category is visible to the next row's lookup
    db.commit()  # also keeps exchange rates downloaded for a preview

    skipped.sort(key=lambda s: s.row)
    summary = summarise_by_category(rows)
    return {
        "dry_run": dry_run,
        "imported": 0 if dry_run else len(rows),
        "total": sum((s["total"] for s in summary), Decimal(0)),
        "summary": summary,
        "currency": file_currency,
        "currency_source": currency_source,
        "rows": rows,
        "skipped": [{"row": s.row, "reason": s.reason} for s in skipped],
    }


def summarise_by_category(rows: list[dict]) -> list[dict]:
    """Count and base-currency total per category, largest total first (ties by name)."""
    groups: dict[str, dict] = {}
    for row in rows:
        group = groups.setdefault(
            row["category"], {"category": row["category"], "count": 0, "total": Decimal(0)}
        )
        group["count"] += 1
        group["total"] += row["base_amount"]
    return sorted(groups.values(), key=lambda g: (-g["total"], g["category"]))


# ---------- Analytics ----------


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
    changes = data.model_dump(exclude_unset=True)
    new_base = changes.pop("base_currency", None)
    if new_base and new_base != user.base_currency:
        change_base_currency(db, user, new_base)
    if "monthly_income" in changes:
        income = changes.pop("monthly_income")
        user.monthly_income = None if income is None else check_places(income, user.base_currency)
    for field, value in changes.items():
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return user


def change_base_currency(db: Session, user: User, new_base: str) -> None:
    """Re-express everything in a new base currency.

    Expenses are converted from what was actually paid at the rate on their own date;
    budgets and the monthly income at today's rate. Nothing changes if a rate is missing
    (exchange.RateUnavailableError is raised before anything is written).
    """
    old_base, today = user.base_currency, date.today()
    expenses = list(db.scalars(select(Expense).where(Expense.user_id == user.id)))
    budgets = list(db.scalars(select(Budget).where(Budget.user_id == user.id)))
    rates = exchange.get_rates(
        db,
        {(e.currency, new_base, e.expense_date) for e in expenses} | {(old_base, new_base, today)},
    )

    for expense in expenses:
        rate = rates[(expense.currency, new_base, expense.expense_date)]
        expense.exchange_rate = rate
        expense.amount = _to_base(expense.original_amount, rate, new_base)
    today_rate = rates[(old_base, new_base, today)]
    for budget in budgets:
        budget.amount = _to_base(budget.amount, today_rate, new_base)
    if user.monthly_income is not None:
        user.monthly_income = round_money(user.monthly_income * today_rate, new_base)
    user.base_currency = new_base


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


def set_budget(db: Session, user: User, data: schemas.BudgetIn) -> Budget:
    """Create the budget for a category, or replace its limit if one exists."""
    amount = check_places(data.amount, user.base_currency)
    category = get_or_create_category(db, data.category)
    db.flush()
    budget = db.scalar(
        select(Budget).where(Budget.user_id == user.id, Budget.category_id == category.id)
    )
    if budget is None:
        budget = Budget(user_id=user.id, category=category, amount=amount)
        db.add(budget)
    else:
        budget.amount = amount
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