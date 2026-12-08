"""Bank sync through Plaid (Sandbox by default).

Flow:
1. POST /banking/connect creates a Plaid Link token for the logged-in user.
2. The frontend opens Plaid Link with it; the person picks their bank and signs in (in the
   Sandbox: any bank, user_good / pass_good). Banks using OAuth open in a pop-up.
3. Link hands the frontend a one-time public token, which it posts to POST /banking/link.
   The API exchanges it for an access token and stores that encrypted. Access tokens never
   reach the browser.
4. POST /banking/sync reads new transactions with Plaid's cursor-based /transactions/sync,
   keeps posted spending, predicts categories and skips anything already saved.

Switched on by PLAID_CLIENT_ID, PLAID_SECRET and TOKEN_ENCRYPTION_KEY.
"""

import os
from datetime import UTC, date, datetime
from decimal import Decimal

import httpx
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import crud, exchange
from app.currencies import check_places, is_supported
from app.models import BankConnection, Expense, User

CLIENT_NAME = "Expense Tracker"  # shown in Plaid Link (30 characters at most)
HISTORY_DAYS = 90  # how far back the first sync reaches
PAGE_SIZE = 500  # the most /transactions/sync returns at once
SYNC_ATTEMPTS = 3  # restarts if the bank's data changes while we page through it
TIMEOUT = 30.0


class BankingError(Exception):
    """Something the person should be told about (bank needs a new sign-in, Plaid is down...)."""


class _PlaidError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# ---------- Configuration ----------


def enabled() -> bool:
    return all(os.getenv(name) for name in ("PLAID_CLIENT_ID", "PLAID_SECRET", "TOKEN_ENCRYPTION_KEY"))


def sandbox() -> bool:
    return os.getenv("PLAID_ENV", "sandbox") != "production"


def _host() -> str:
    return "https://sandbox.plaid.com" if sandbox() else "https://production.plaid.com"


def country_codes() -> list[str]:
    codes = os.getenv("PLAID_COUNTRY_CODES") or "GB"
    return [code.strip().upper() for code in codes.split(",") if code.strip()]


def http_client() -> httpx.Client:
    """Replaced in tests with a client whose transport answers like Plaid."""
    return httpx.Client(timeout=TIMEOUT)


# ---------- Token encryption ----------


def _fernet() -> Fernet:
    key = os.getenv("TOKEN_ENCRYPTION_KEY", "").strip()
    try:
        return Fernet(key)
    except ValueError:
        raise BankingError(
            "This site's TOKEN_ENCRYPTION_KEY isn't a valid key: it must be the 44-character "
            "text printed by Fernet.generate_key() (see the README)."
        ) from None


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken:
        raise BankingError("This bank connection can't be read any more; connect it again.") from None


# ---------- Talking to Plaid ----------


def _post(path: str, body: dict) -> dict:
    headers = {
        "PLAID-CLIENT-ID": os.environ["PLAID_CLIENT_ID"],
        "PLAID-SECRET": os.environ["PLAID_SECRET"],
    }
    try:
        with http_client() as client:
            response = client.post(f"{_host()}{path}", json=body, headers=headers)
    except httpx.HTTPError:
        raise BankingError("Plaid couldn't be reached. Try again in a moment.") from None
    try:
        data = response.json()
    except ValueError:
        data = {}
    if response.status_code != 200:
        raise _PlaidError(str(data.get("error_code") or response.status_code))
    return data


# ---------- Connecting ----------


def link_token(user: User) -> str:
    """A short-lived token that opens Plaid Link for this user."""
    try:
        data = _post("/link/token/create", {
            "client_name": CLIENT_NAME,
            "language": "en",
            "country_codes": country_codes(),
            "user": {"client_user_id": str(user.id)},  # our id, never personal details
            "products": ["transactions"],
            "transactions": {"days_requested": HISTORY_DAYS},
        })
    except _PlaidError as error:
        raise BankingError(
            f"Plaid couldn't start a bank connection ({error.code}). Try again later."
        ) from None
    return data["link_token"]


def connect(db: Session, user: User, public_token: str, institution: str | None) -> BankConnection:
    """Exchange Link's one-time public token for an access token and save the connection."""
    try:
        data = _post("/item/public_token/exchange", {"public_token": public_token})
    except _PlaidError:
        raise BankingError("The bank connection didn't go through. Connect again.") from None
    connection = BankConnection(
        user_id=user.id,
        provider=((institution or "").strip() or "Your bank")[:100],
        item_id=data["item_id"],
        access_token=encrypt(data["access_token"]),
    )
    db.add(connection)
    db.commit()
    db.refresh(connection)
    return connection


def list_connections(db: Session, user: User) -> list[BankConnection]:
    return list(
        db.scalars(
            select(BankConnection)
            .where(BankConnection.user_id == user.id)
            .order_by(BankConnection.id)
        )
    )


def disconnect(db: Session, user: User, connection_id: int) -> bool:
    connection = db.get(BankConnection, connection_id)
    if connection is None or connection.user_id != user.id:
        return False
    try:  # tell Plaid to drop the connection too; forgetting it here matters most
        _post("/item/remove", {"access_token": decrypt(connection.access_token)})
    except (_PlaidError, BankingError):
        pass
    db.delete(connection)  # synced expenses stay; they are the person's own records
    db.commit()
    return True


# ---------- Syncing ----------


def _new_transactions(connection: BankConnection) -> tuple[list[dict], str | None, bool]:
    """(added transactions, cursor to save, still loading) since the saved cursor."""
    access_token = decrypt(connection.access_token)
    for _ in range(SYNC_ATTEMPTS):
        added, cursor = [], connection.sync_cursor
        try:
            while True:
                body = {"access_token": access_token, "count": PAGE_SIZE}
                if cursor:
                    body["cursor"] = cursor
                page = _post("/transactions/sync", body)
                added.extend(page.get("added", []))
                cursor = page.get("next_cursor") or cursor
                if not page.get("has_more"):
                    loading = page.get("transactions_update_status") == "NOT_READY"
                    return added, cursor, loading
        except _PlaidError as error:
            if error.code == "TRANSACTIONS_SYNC_MUTATION_DURING_PAGINATION":
                continue  # start again from the saved cursor, as Plaid asks
            if error.code == "ITEM_LOGIN_REQUIRED":
                raise BankingError(
                    f"{connection.provider} needs you to sign in again: disconnect it and "
                    "connect it again."
                ) from None
            raise BankingError(f"{connection.provider} returned an error. Try again later.") from None
    raise BankingError(f"{connection.provider} was busy updating. Try again in a moment.")


def spending_rows(transactions: list[dict]) -> list[dict]:
    """Posted money going out as expense rows; money in, pending and unusable rows are left out."""
    rows = []
    for item in transactions:
        if item.get("pending"):
            continue  # it comes back under a new id once posted
        currency = str(item.get("iso_currency_code") or "").upper()
        try:
            amount = Decimal(str(item["amount"]))
            if amount <= 0:  # Plaid: positive is money out, negative money in
                continue
            amount = check_places(amount, currency)
            day = date.fromisoformat(str(item["date"]))
        except (KeyError, ValueError, ArithmeticError):
            continue
        if not is_supported(currency) or not item.get("transaction_id"):
            continue
        rows.append({
            "external_id": f"plaid:{item['transaction_id']}",
            "expense_date": day,
            "amount": amount,
            "currency": currency,
            "note": (item.get("merchant_name") or item.get("name") or "").strip()[:255] or None,
        })
    return rows


def save_rows(db: Session, user: User, rows: list[dict]) -> dict:
    """Store new rows with predicted categories; return what the import reveal shows."""
    known = set(
        db.scalars(
            select(Expense.external_id).where(
                Expense.user_id == user.id, Expense.external_id.is_not(None)
            )
        )
    )
    # Also skip what a statement upload already added (same date, amount, currency, note).
    uploaded = set(
        db.execute(
            select(Expense.expense_date, Expense.original_amount, Expense.currency, Expense.note)
            .where(Expense.user_id == user.id, Expense.external_id.is_(None))
        ).all()
    )
    new, skipped = [], 0
    for row in rows:
        key = (row["expense_date"], row["amount"], row["currency"], row["note"])
        if row["external_id"] in known or key in uploaded:
            skipped += 1
            continue
        known.add(row["external_id"])
        new.append(row)

    rates = exchange.get_rates(db, {(r["currency"], user.base_currency, r["expense_date"]) for r in new})
    model = crud.train_classifier(db, user.id)
    saved = []
    for row in new:
        predicted, confidence = model.predict(row["note"])
        category = predicted if predicted and confidence >= crud.PREDICTION_THRESHOLD else crud.DEFAULT_CATEGORY
        rate = rates[(row["currency"], user.base_currency, row["expense_date"])]
        base_amount = crud._to_base(row["amount"], rate, user.base_currency)
        db.add(Expense(
            user_id=user.id, amount=base_amount, original_amount=row["amount"],
            currency=row["currency"], exchange_rate=rate, note=row["note"],
            category=crud.get_or_create_category(db, category),
            expense_date=row["expense_date"], external_id=row["external_id"],
        ))
        db.flush()  # a new category must be visible to the next row
        saved.append({**row, "category": category, "base_amount": base_amount})

    summary = crud.summarise_by_category(saved)
    return {
        "imported": len(saved),
        "skipped_duplicates": skipped,
        "total": sum((s["total"] for s in summary), Decimal(0)),
        "summary": summary,
    }


def sync(db: Session, user: User) -> dict:
    """Fetch new spending from every connected bank."""
    connections = list_connections(db, user)
    if not connections:
        raise BankingError("Connect a bank first.")
    rows, cursors, loading = [], {}, False
    for connection in connections:
        added, cursor, still_loading = _new_transactions(connection)
        rows.extend(spending_rows(added))
        cursors[connection.id] = cursor
        loading = loading or still_loading
    result = save_rows(db, user, rows)
    now = datetime.now(UTC)
    for connection in connections:  # cursors move on only once the expenses are saved
        connection.sync_cursor = cursors[connection.id]
        connection.last_synced_at = now
    db.commit()
    return {**result, "still_loading": loading, "synced_at": now}
