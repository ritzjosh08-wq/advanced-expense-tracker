from datetime import date

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    user = user_from_token(db, token)
    if user is None:
        raise credentials_error
    return user


def user_from_token(db: Session, token: str | None) -> User | None:
    """The user a JWT belongs to, or None if it is invalid, expired or revoked."""
    decoded = decode_access_token(token) if token else None
    if decoded is None:
        return None
    user_id, issued_at = decoded
    user = db.get(User, user_id)
    if user is None:
        return None
    # A password reset logs out every session that was signed in before it.
    if user.password_changed_at and issued_at < user.password_changed_at.timestamp():
        return None
    return user


def expense_filters(
    category: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> dict:
    """Query-string filters shared by the expense list, export and stats endpoints."""
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="start_date must be on or before end_date",
        )
    return {"category": category, "start_date": start_date, "end_date": end_date}
