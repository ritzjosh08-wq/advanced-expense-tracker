import math

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import assistant, schemas
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User

router = APIRouter(prefix="/assistant", tags=["Ask your data"])


@router.get("/status", response_model=schemas.AssistantStatus)
def assistant_status():
    """Whether the assistant is switched on (it needs ANTHROPIC_API_KEY on the API)."""
    return {
        "enabled": assistant.enabled(),
        "model": assistant.model() if assistant.enabled() else None,
        "hourly_limit": assistant.limiter.limit,
    }


@router.post("/ask", response_model=schemas.AssistantAnswer)
def ask(
    data: schemas.AssistantQuestion,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Answer a question about your own expenses, using read-only tools scoped to you."""
    if not assistant.enabled():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "The assistant is not switched on for this site.")
    wait = assistant.limiter.check(current_user.id)
    if wait is not None:
        minutes = max(1, math.ceil(wait / 60))
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"You've asked {assistant.limiter.limit} questions this hour. Try again in {minutes} min.",
            headers={"Retry-After": str(math.ceil(wait))},
        )
    history = [turn.model_dump() for turn in data.history]
    while history and history[0]["role"] != "user":
        history.pop(0)  # a conversation must start with a question
    try:
        return assistant.ask(db, current_user, data.question, history)
    except assistant.AssistantUnavailable as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from None
