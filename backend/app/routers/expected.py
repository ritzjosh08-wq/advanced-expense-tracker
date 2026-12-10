""""This is expected": keep planned expenses out of Unusual expenses.

POST/DELETE /expenses/{id}/expected mark or unmark one expense (or add/remove a rule for
its merchant or category); GET/PUT /insights/expected-rules list and edit the rules and
the essential categories. Everything is scoped to the signed-in user: another user's
expense is a 404.
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app import crud, schemas
from app.analytics.anomalies import DEFAULT_ESSENTIAL
from app.database import get_db
from app.dependencies import get_current_user
from app.models import Expense, User

router = APIRouter(tags=["Expected expenses"])


def _own_expense(db: Session, user: User, expense_id: int) -> Expense:
    expense = crud.get_expense(db, user.id, expense_id)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    return expense


@router.post("/expenses/{expense_id}/expected", response_model=schemas.ExpectedResult)
def mark_expected(
    expense_id: int,
    data: schemas.ExpectedIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Mark as expected: just this one, or always for its merchant or category."""
    expense = _own_expense(db, current_user, expense_id)
    try:
        rule = crud.mark_expected(db, current_user, expense, data.scope, data.label)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error)) from None
    return schemas.ExpectedResult(expense_id=expense.id, scope=data.scope, rule=rule)


@router.delete("/expenses/{expense_id}/expected", status_code=status.HTTP_204_NO_CONTENT)
def unmark_expected(
    expense_id: int,
    scope: Literal["this", "merchant", "category", "all"] = Query(default="all"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Undo: by default clears the expense's own flag and any rule matching it."""
    expense = _own_expense(db, current_user, expense_id)
    crud.unmark_expected(db, current_user, expense, scope)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _settings(db: Session, user: User) -> schemas.ExpectedSettings:
    return schemas.ExpectedSettings(
        rules=crud.list_expected_rules(db, user.id),
        essential_categories=DEFAULT_ESSENTIAL if user.essential_categories is None else user.essential_categories,
        default_essential_categories=DEFAULT_ESSENTIAL,
    )


@router.get("/insights/expected-rules", response_model=schemas.ExpectedSettings)
def expected_rules(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """The user's "always expected" rules and the categories never flagged as unusual."""
    return _settings(db, current_user)


@router.put("/insights/expected-rules", response_model=schemas.ExpectedSettings)
def update_expected_rules(
    data: schemas.ExpectedSettingsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Remove rules and/or edit the essential categories."""
    crud.update_expected_settings(db, current_user, data)
    db.refresh(current_user)
    return _settings(db, current_user)
