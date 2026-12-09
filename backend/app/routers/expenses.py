from datetime import date

import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app import crud, importer, results, schemas
from app.database import get_db
from app.dependencies import expense_filters, get_current_user
from app.models import User

router = APIRouter(prefix="/expenses", tags=["Expenses"])


@router.get("", response_model=list[schemas.ExpenseOut])
def list_expenses(
    filters: dict = Depends(expense_filters),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return results.expenses(db, current_user, **filters)


@router.get("/export", response_class=Response)
def export_expenses(
    filters: dict = Depends(expense_filters),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Download the (optionally filtered) expenses as a CSV file."""
    csv_text = crud.export_expenses_csv(db, current_user.id, **filters)
    filename = f"expenses-{date.today().isoformat()}.csv"
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


MAX_IMPORT_BYTES = 2 * 1024 * 1024


def _chosen_categories(raw: str | None) -> dict[int, str]:
    """{row number: category name} from the preview's JSON, checked."""
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        chosen = {int(row): str(name).strip() for row, name in data.items()}
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, 'categories must look like {"12": "Food"}'
        ) from None
    if any(len(name) > 50 for name in chosen.values()):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Category names are 50 characters at most"
        )
    return chosen


@router.post("/import", response_model=schemas.ImportResult)
async def import_expenses(
    file: UploadFile = File(description="Bank statement: CSV, PDF, QIF (Quicken/Money) or OFX"),
    dry_run: bool = Query(default=False, description="Preview the rows without saving them"),
    currency: schemas.CurrencyCode | None = Query(
        default=None, description="The file's currency, if it isn't found in the file"
    ),
    categories: str | None = Form(
        default=None, description='Categories chosen in the preview, as JSON: {"12": "Food"}'
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Import expenses from a bank statement (CSV, PDF, QIF or OFX).

    Each row's category is the one chosen in the preview, else the file's category column,
    else "Uncategorised". Rows already in the account are skipped.
    """
    chosen = _chosen_categories(categories)
    raw = await file.read(MAX_IMPORT_BYTES + 1)
    if len(raw) > MAX_IMPORT_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail="File is larger than 2 MB"
        )
    try:
        return crud.import_expenses(
            db, current_user, raw, dry_run, file.filename, currency, chosen
        )
    except importer.ImportFileError as err:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(err))


@router.get("/{expense_id}", response_model=schemas.ExpenseOut)
def get_expense(
    expense_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    expense = crud.get_expense(db, current_user.id, expense_id)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    return expense


@router.post("", response_model=schemas.ExpenseOut, status_code=status.HTTP_201_CREATED)
def create_expense(
    data: schemas.ExpenseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return crud.create_expense(db, current_user, data)


@router.patch("/{expense_id}", response_model=schemas.ExpenseOut)
def update_expense(
    expense_id: int,
    data: schemas.ExpenseUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    expense = crud.update_expense(db, current_user, expense_id, data)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    return expense


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(
    expense_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not crud.delete_expense(db, current_user.id, expense_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
