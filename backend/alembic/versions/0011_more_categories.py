"""Add common categories (Groceries, Gym, Health, ...) so they appear as suggestions.

Revision ID: 0011_more_categories
Revises: 0010_category_icons
"""

import sqlalchemy as sa
from alembic import op

revision = "0011_more_categories"
down_revision = "0010_category_icons"
branch_labels = None
depends_on = None

NEW_CATEGORIES = ["Groceries", "Gym", "Health", "Coffee", "Bills", "Phone", "Transport",
                  "Subscriptions", "Education", "Gifts", "Pets"]


def upgrade() -> None:
    categories = sa.table("categories", sa.column("name", sa.String))
    existing = {row[0].lower() for row in op.get_bind().execute(sa.select(categories.c.name))}
    missing = [name for name in NEW_CATEGORIES if name.lower() not in existing]
    if missing:
        op.bulk_insert(categories, [{"name": name} for name in missing])


def downgrade() -> None:
    # Categories may already be used by expenses, so they are left in place.
    pass
