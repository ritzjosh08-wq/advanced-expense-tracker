"""Category icons: each user's own emoji or icon for a category.

A new table only; no existing data changes.

Revision ID: 0010_category_icons
Revises: 0009_speed
Create Date: 2026-12-09
"""

import sqlalchemy as sa
from alembic import op

revision = "0010_category_icons"
down_revision = "0009_speed"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "category_icons",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category_id", sa.Integer(), sa.ForeignKey("categories.id", ondelete="CASCADE"), nullable=False),
        sa.Column("icon", sa.String(48), nullable=False),
        sa.UniqueConstraint("user_id", "category_id", name="uq_category_icons_user_category"),
    )


def downgrade() -> None:
    op.drop_table("category_icons")
