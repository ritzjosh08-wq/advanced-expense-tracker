from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import banking, schemas
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User

router = APIRouter(prefix="/banking", tags=["Open Banking"])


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


@router.post("/connect", response_model=schemas.BankAuthLink)
def start_connect(current_user: User = Depends(get_current_user)):
    """The TrueLayer page where you choose your bank and sign in (valid for 10 minutes)."""
    _require_enabled()
    return {"url": banking.auth_link(current_user)}


@router.post("/callback", response_model=schemas.BankConnectionOut, status_code=status.HTTP_201_CREATED)
def finish_connect(
    data: schemas.BankCallback,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Exchange the code TrueLayer returned for tokens, stored encrypted."""
    _require_enabled()
    try:
        return banking.connect(db, current_user, data.code, data.state)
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
