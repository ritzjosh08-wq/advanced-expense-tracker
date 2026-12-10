""""This is expected": a flag and label on expenses, per-user rules and essential categories.

Existing expenses become "not expected" (the column's default); existing users keep the
default essential-category list (NULL). New table expected_rules is empty.

Revision ID: 0012_expected_expenses
Revises: 0011_more_categories
Create Date: 2026-12-10
"""

import sqlalchemy as sa
from alembic import op

revision = "0012_expected_expenses"
down_revision = "0011_more_categories"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("expenses", sa.Column("expected", sa.Boolean(), server_default="false", nullable=False))
    op.add_column("expenses", sa.Column("expected_label", sa.String(60), nullable=True))
    op.add_column("users", sa.Column("essential_categories", sa.JSON(), nullable=True))
    op.create_table(
        "expected_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("value", sa.String(80), nullable=False),
        sa.Column("label", sa.String(60), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "kind", "value", name="uq_expected_rules_user_kind_value"),
    )
    op.create_index("ix_expected_rules_user_id", "expected_rules", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_expected_rules_user_id", table_name="expected_rules")
    op.drop_table("expected_rules")
    op.drop_column("users", "essential_categories")
    op.drop_column("expenses", "expected_label")
    op.drop_column("expenses", "expected")
