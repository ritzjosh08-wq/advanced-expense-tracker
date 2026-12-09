import os
from html import escape

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app import crud, market_stream, schemas
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.email import send_email
from app.security import create_access_token

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post("/register", response_model=schemas.UserOut, status_code=status.HTTP_201_CREATED)
def register(data: schemas.UserCreate, db: Session = Depends(get_db)):
    if crud.get_user_by_email(db, data.email) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    return crud.create_user(db, data)


@router.post("/login", response_model=schemas.Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = crud.authenticate_user(db, form_data.username, form_data.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return schemas.Token(access_token=create_access_token(user.id))


@router.get("/demo", response_model=schemas.DemoStatus)
def demo_status(db: Session = Depends(get_db)):
    """Whether the one-click demo login is available."""
    return schemas.DemoStatus(enabled=crud.get_demo_user(db) is not None)


@router.post("/demo", response_model=schemas.Token)
def demo_login(db: Session = Depends(get_db)):
    """Log in to the shared demo account without a password (only when DEMO_EMAIL is set)."""
    user = crud.get_demo_user(db)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="The demo is not available")
    return schemas.Token(access_token=create_access_token(user.id))


@router.get("/me", response_model=schemas.UserOut)
def me(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/me", response_model=schemas.UserOut)
def update_me(
    data: schemas.UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update your settings: monthly income (null clears it) and base currency.

    Changing the base currency converts every expense at the rate on its date, and the
    budgets and income at today's rate.
    """
    return crud.update_user(db, current_user, data)



FORGOT_PASSWORD_MESSAGE = (
    "If an account exists for that email, we've sent a link to reset the password."
)


def reset_link(token: str) -> str:
    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
    return f"{frontend_url}/reset-password?token={token}"


def reset_email(user: User, link: str) -> tuple[str, str]:
    name = " ".join(part for part in (user.title, user.last_name) if part) or "there"
    text = (
        f"Hello {name},\n\n"
        "We received a request to reset the password for your Expense Tracker account.\n"
        f"Use this link within 30 minutes to choose a new password:\n\n{link}\n\n"
        "If you didn't ask for this, you can ignore this email; your password won't change."
    )
    html = f"""
    <div style="font-family: Georgia, serif; color: #14213D; max-width: 520px">
      <p>Hello {escape(name)},</p>
      <p>We received a request to reset the password for your Expense Tracker account.
         This link works for 30 minutes.</p>
      <p><a href="{escape(link)}" style="display: inline-block; background: #14213D;
         color: #ffffff; padding: 12px 20px; border-radius: 6px; text-decoration: none;
         font-family: Arial, sans-serif">Choose a new password</a></p>
      <p style="color: #64748B; font-size: 14px">If you didn't ask for this, you can ignore
         this email; your password won't change.</p>
    </div>
    """
    return text, html


# TEMPORARY (testing): wipe all of the logged-in user's data. Off unless ALLOW_DATA_RESET=true.
def data_reset_enabled() -> bool:
    return os.getenv("ALLOW_DATA_RESET", "").lower() == "true"


@router.delete("/me/data", response_model=schemas.MessageOut)
def reset_my_data(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not data_reset_enabled():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    crud.reset_user_data(db, current_user)
    market_stream.symbols_changed()  # the watchlist and trades are gone
    return schemas.MessageOut(detail="All your data was deleted.")


@router.post("/forgot-password", response_model=schemas.MessageOut, status_code=status.HTTP_202_ACCEPTED)
def forgot_password(
    data: schemas.ForgotPasswordIn,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Email a password-reset link to the address, if it belongs to an account.

    The response is the same either way, so it cannot be used to find out which
    email addresses are registered.
    """
    user = crud.get_user_by_email(db, data.email)
    if user is not None:
        token = crud.create_password_reset(db, user)
        if token is not None:
            text, html = reset_email(user, reset_link(token))
            background_tasks.add_task(
                send_email, user.email, "Reset your Expense Tracker password", text, html
            )
    return {"detail": FORGOT_PASSWORD_MESSAGE}


@router.post("/reset-password", response_model=schemas.MessageOut)
def reset_password(data: schemas.ResetPasswordIn, db: Session = Depends(get_db)):
    """Choose a new password using the token from the emailed link."""
    if crud.reset_password(db, data.token, data.password) is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This reset link is invalid or has expired. Request a new one.",
        )
    return {"detail": "Your password has been changed. You can now log in."}
