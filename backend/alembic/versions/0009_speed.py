"""Speed: a data version per user for the results cache, and expense indexes.

users.data_version starts at 0 for everyone; nothing else changes. The single-column
index on expenses.user_id is replaced by (user_id, expense_date), which serves the same
lookups and also the date-ordered and date-filtered ones.

Revision ID: 0009_speed
Revises: 0008_markets
Create Date: 2026-12-09
"""

import sqlalchemy as sa
from alembic import op

revision = "0009_speed"
down_revision = "0008_markets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("data_version", sa.Integer(), server_default="0", nullable=False))
    op.create_index("ix_expenses_user_date", "expenses", ["user_id", "expense_date"])
    op.create_index("ix_expenses_category_id", "expenses", ["category_id"])
    op.drop_index("ix_expenses_user_id", table_name="expenses")


def downgrade() -> None:
    op.create_index("ix_expenses_user_id", "expenses", ["user_id"])
    op.drop_index("ix_expenses_category_id", table_name="expenses")
    op.drop_index("ix_expenses_user_date", table_name="expenses")
    op.drop_column("users", "data_version")
