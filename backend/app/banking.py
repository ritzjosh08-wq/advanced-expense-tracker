"""UK Open Banking through TrueLayer's Data API (sandbox by default).

Flow:
1. POST /banking/connect returns TrueLayer's auth link. Its `state` is a short-lived JWT
   naming the user, so a callback can only attach a bank to the person who started it.
2. The person signs in to their bank (in the sandbox: Mock Bank, john / doe) and TrueLayer
   sends them back to the frontend's /bank/callback with a one-time code.
3. The frontend posts the code and state to POST /banking/callback; the API exchanges the
   code for tokens and stores them encrypted. Tokens never reach the browser.
4. POST /banking/sync fetches card and account transactions, keeps the spending (debits),
   predicts categories and skips anything already saved.

Switched on by TRUELAYER_CLIENT_ID, TRUELAYER_CLIENT_SECRET and TOKEN_ENCRYPTION_KEY.
"""

import os
import secrets
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from urllib.parse import urlencode

import httpx
import jwt
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import crud, exchange
from app.currencies import check_places, is_supported
from app.models import BankConnection, Expense, User
from app.security import ALGORITHM, SECRET_KEY

SCOPES = "info accounts balance cards transactions offline_access"
STATE_MINUTES = 10
FIRST_SYNC_DAYS = 90  # how far back the first sync reaches
OVERLAP_DAYS = 3  # later syncs re-read a few days, as banks post some transactions late
TIMEOUT = 20.0


class BankingError(Exception):
    """Something the person should be told about (expired link, bank unavailable...)."""


# ---------- Configuration ----------


def enabled() -> bool:
    return all(
        os.getenv(name)
        for name in ("TRUELAYER_CLIENT_ID", "TRUELAYER_CLIENT_SECRET", "TOKEN_ENCRYPTION_KEY")
    )


def sandbox() -> bool:
    return os.getenv("TRUELAYER_ENV", "sandbox") != "live"


def _auth_host() -> str:
    return "https://auth.truelayer-sandbox.com" if sandbox() else "https://auth.truelayer.com"


def _api_host() -> str:
    return "https://api.truelayer-sandbox.com" if sandbox() else "https://api.truelayer.com"


def redirect_uri() -> str:
    frontend = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
    return os.getenv("TRUELAYER_REDIRECT_URI") or f"{frontend}/bank/callback"


def http_client() -> httpx.Client:
    """Replaced in tests with a client whose transport answers like TrueLayer."""
    return httpx.Client(timeout=TIMEOUT)


# ---------- Token encryption ----------


def _fernet() -> Fernet:
    try:
        return Fernet(os.environ["TOKEN_ENCRYPTION_KEY"])
    except (KeyError, ValueError):
        raise BankingError("Bank connections are not set up on this site.") from None


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken:
        raise BankingError("This bank connection can't be read any more; connect it again.") from None


# ---------- Connecting ----------


def auth_link(user: User) -> str:
    state = jwt.encode(
        {
            "sub": str(user.id),
            "purpose": "bank-connect",
            "nonce": secrets.token_urlsafe(8),
            "exp": datetime.now(UTC) + timedelta(minutes=STATE_MINUTES),
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )
    params = {
        "response_type": "code",
        "client_id": os.environ["TRUELAYER_CLIENT_ID"],
        "scope": SCOPES,
        "redirect_uri": redirect_uri(),
        "state": state,
        # The sandbox offers TrueLayer's Mock Bank; live offers every UK bank.
        "providers": "uk-cs-mock" if sandbox() else "uk-ob-all uk-oauth-all",
    }
    return f"{_auth_host()}/?{urlencode(params)}"


def check_state(state: str, user: User) -> None:
    try:
        payload = jwt.decode(state, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise BankingError("The bank link expired. Start connecting again.") from None
    except jwt.InvalidTokenError:
        raise BankingError("That bank link isn't valid. Start connecting again.") from None
    if payload.get("purpose") != "bank-connect" or payload.get("sub") != str(user.id):
        raise BankingError("That bank link was started by a different account.")


def _token_request(fields: dict) -> dict:
    body = {
        "client_id": os.environ["TRUELAYER_CLIENT_ID"],
        "client_secret": os.environ["TRUELAYER_CLIENT_SECRET"],
        **fields,
    }
    try:
        with http_client() as client:
            response = client.post(f"{_auth_host()}/connect/token", json=body)
    except httpx.HTTPError:
        raise BankingError("TrueLayer couldn't be reached. Try again in a moment.") from None
    if response.status_code != 200:
        raise BankingError("The bank didn't accept the connection. Start connecting again.")
    return response.json()


def _store_tokens(connection: BankConnection, tokens: dict) -> None:
    connection.access_token = encrypt(tokens["access_token"])
    if tokens.get("refresh_token"):
        connection.refresh_token = encrypt(tokens["refresh_token"])
    connection.expires_at = datetime.now(UTC) + timedelta(seconds=int(tokens.get("expires_in", 3600)))


def _get(path: str, access_token: str) -> list[dict]:
    try:
        with http_client() as client:
            response = client.get(
                f"{_api_host()}/data/v1{path}", headers={"Authorization": f"Bearer {access_token}"}
            )
    except httpx.HTTPError:
        raise BankingError("The bank couldn't be reached. Try again in a moment.") from None
    if response.status_code == 501:  # the provider doesn't offer this (e.g. no cards)
        return []
    if response.status_code == 401:
        raise BankingError("The bank connection has expired; connect it again.")
    if response.status_code != 200:
        raise BankingError("The bank returned an error. Try again later.")
    return response.json().get("results", [])


def connect(db: Session, user: User, code: str, state: str) -> BankConnection:
    """Exchange the one-time code for tokens and save the connection."""
    check_state(state, user)
    tokens = _token_request(
        {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri()}
    )
    info = _get("/me", tokens["access_token"])
    provider = (info[0].get("provider", {}).get("display_name") if info else None) or "Your bank"
    connection = BankConnection(user_id=user.id, provider=provider[:100])
    _store_tokens(connection, tokens)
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
    db.delete(connection)  # synced expenses stay; they are the person's own records
    db.commit()
    return True


# ---------- Syncing ----------


def _access_token(db: Session, connection: BankConnection) -> str:
    """A valid access token, refreshed first if it has (nearly) expired."""
    if connection.expires_at > datetime.now(UTC) + timedelta(minutes=1):
        return decrypt(connection.access_token)
    if not connection.refresh_token:
        raise BankingError(f"The connection to {connection.provider} has expired; connect it again.")
    tokens = _token_request(
        {"grant_type": "refresh_token", "refresh_token": decrypt(connection.refresh_token)}
    )
    _store_tokens(connection, tokens)
    db.flush()
    return tokens["access_token"]


def _transactions(access_token: str, start: date, end: date) -> list[dict]:
    query = f"?{urlencode({'from': start.isoformat(), 'to': end.isoformat()})}"
    found = []
    for kind in ("accounts", "cards"):
        for source in _get(f"/{kind}", access_token):
            found.extend(_get(f"/{kind}/{source['account_id']}/transactions{query}", access_token))
    return found


def spending_rows(transactions: list[dict]) -> list[dict]:
    """Debits as expense rows; credits (money coming in) and unusable rows are left out."""
    rows = []
    for item in transactions:
        if item.get("transaction_type") != "DEBIT":
            continue
        currency = str(item.get("currency", "")).upper()
        try:
            amount = check_places(abs(Decimal(str(item["amount"]))), currency)
            day = date.fromisoformat(str(item["timestamp"])[:10])
        except (KeyError, ValueError, ArithmeticError):
            continue
        if amount == 0 or not is_supported(currency):
            continue
        ident = item.get("normalised_provider_transaction_id") or item.get("transaction_id")
        rows.append({
            "external_id": f"truelayer:{ident}",
            "expense_date": day,
            "amount": amount,
            "currency": currency,
            "note": (item.get("merchant_name") or item.get("description") or "").strip()[:255] or None,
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
    today = date.today()
    rows = []
    for connection in connections:
        last = connection.last_synced_at
        start = (last.date() - timedelta(days=OVERLAP_DAYS)) if last else today - timedelta(days=FIRST_SYNC_DAYS)
        rows.extend(spending_rows(_transactions(_access_token(db, connection), start, today)))
    result = save_rows(db, user, rows)
    now = datetime.now(UTC)
    for connection in connections:
        connection.last_synced_at = now
    db.commit()
    return {**result, "synced_at": now}
