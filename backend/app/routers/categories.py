from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import crud, schemas
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[schemas.CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return crud.list_categories(db)


@router.get("/icons", response_model=dict[str, str])
def category_icons(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    """The icons you picked for categories: {category: emoji or "lucide:<icon-name>"}.
    Categories you haven't changed aren't listed; the app shows their default icon."""
    return crud.get_category_icons(db, current_user.id)


@router.put("/{name}/icon", status_code=status.HTTP_204_NO_CONTENT)
def set_category_icon(
    name: str,
    data: schemas.CategoryIconIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Pick an emoji or icon for a category (only you see it); null goes back to the default."""
    if not crud.set_category_icon(db, current_user.id, name, data.icon):
        raise HTTPException(status_code=404, detail="No category with that name")
