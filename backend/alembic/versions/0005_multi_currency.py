"""Multi-currency: a base currency per user, the original currency and rate per expense,
and a cache of daily exchange rates.

Existing expenses were all entered in pounds, so they become GBP at a rate of 1 with
their amounts unchanged. Money columns lose their fixed 2-decimal scale because some
currencies use 0 (JPY) or 3 (KWD) decimals; existing values keep their exact digits.

Revision ID: 0005_multi_currency
Revises: 0004_monthly_income
Create Date: 2026-12-08
"""

import sqlalchemy as sa
from alembic import op

revision = "0005_multi_currency"
down_revision = "0004_monthly_income"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "exchange_rates",
        sa.Column("rate_date", sa.Date(), primary_key=True),
        sa.Column("currency", sa.String(3), primary_key=True),
        sa.Column("per_euro", sa.Numeric(), nullable=False),
    )

    op.add_column(
        "users", sa.Column("base_currency", sa.String(3), server_default="GBP", nullable=False)
    )
    op.alter_column("users", "monthly_income", type_=sa.Numeric(), existing_nullable=True)
    op.alter_column("budgets", "amount", type_=sa.Numeric(), existing_nullable=False)
    op.alter_column("expenses", "amount", type_=sa.Numeric(), existing_nullable=False)

    # Add as nullable, fill in for existing rows, then require them.
    op.add_column("expenses", sa.Column("original_amount", sa.Numeric(), nullable=True))
    op.add_column("expenses", sa.Column("currency", sa.String(3), nullable=True))
    op.add_column("expenses", sa.Column("exchange_rate", sa.Numeric(), nullable=True))
    op.execute(
        """
        UPDATE expenses
        SET original_amount = expenses.amount,
            currency = users.base_currency,
            exchange_rate = 1
        FROM users
        WHERE users.id = expenses.user_id
        """
    )
    for column in ("original_amount", "currency", "exchange_rate"):
        op.alter_column("expenses", column, nullable=False)


def downgrade() -> None:
    # Amounts go back to 2 decimal places (rounded) in each user's base currency.
    op.drop_column("expenses", "exchange_rate")
    op.drop_column("expenses", "currency")
    op.drop_column("expenses", "original_amount")
    op.alter_column("expenses", "amount", type_=sa.Numeric(10, 2), existing_nullable=False)
    op.alter_column("budgets", "amount", type_=sa.Numeric(10, 2), existing_nullable=False)
    op.alter_column("users", "monthly_income", type_=sa.Numeric(10, 2), existing_nullable=True)
    op.drop_column("users", "base_currency")
    op.drop_table("exchange_rates")
