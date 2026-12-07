"""Add users.monthly_income for the savings plan.

Revision ID: 0004_monthly_income
Revises: 0003_profile_reset
Create Date: 2026-12-07
"""

import sqlalchemy as sa
from alembic import op

revision = "0004_monthly_income"
down_revision = "0003_profile_reset"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("monthly_income", sa.Numeric(10, 2), nullable=True))


def downgrade() -> None:
    op.drop_column("users", "monthly_income")
