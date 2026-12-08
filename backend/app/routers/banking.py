from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import banking, schemas
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User

router = APIRouter(prefix="/banking", tags=["Bank sync"])


def _require_enabled() -> None:
    if not banking.enabled():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Bank connections are not set up on this site.")


def _fail(error: banking.BankingError) -> HTTPException:
    return HTTPException(status.HTTP_400_BAD_REQUEST, str(error))


@router.get("/status", response_model=schemas.BankingStatus)
def banking_status(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Whether bank sync is available, and your connected banks."""
    return {
        "enabled": banking.enabled(),
        "sandbox": banking.sandbox(),
        "connections": banking.list_connections(db, current_user),
    }


@router.post("/connect", response_model=schemas.BankLinkToken)
def start_connect(current_user: User = Depends(get_current_user)):
    """A Plaid Link token: the frontend opens Link with it to choose a bank and sign in."""
    _require_enabled()
    try:
        return {"link_token": banking.link_token(current_user)}
    except banking.BankingError as error:
        raise _fail(error) from None


@router.post("/link", response_model=schemas.BankConnectionOut, status_code=status.HTTP_201_CREATED)
def finish_connect(
    data: schemas.BankLinked,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Exchange the public token Plaid Link returned for an access token, stored encrypted."""
    _require_enabled()
    try:
        return banking.connect(db, current_user, data.public_token, data.institution)
    except banking.BankingError as error:
        raise _fail(error) from None


@router.post("/sync", response_model=schemas.SyncResult)
def sync(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """Fetch new spending from your connected banks; transactions already saved are skipped."""
    _require_enabled()
    try:
        return banking.sync(db, current_user)
    except banking.BankingError as error:
        db.rollback()
        raise _fail(error) from None


@router.delete("/connections/{connection_id}", status_code=status.HTTP_204_NO_CONTENT)
def disconnect(
    connection_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Forget a bank connection and its tokens. Expenses already synced are kept."""
    if not banking.disconnect(db, current_user, connection_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Bank connection not found")
