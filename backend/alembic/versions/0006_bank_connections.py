"""Open Banking: bank connections with encrypted tokens, and an external id on expenses.

Existing expenses get no external id (NULL), which the unique constraint allows any number
of times, so no existing data changes.

Revision ID: 0006_bank_connections
Revises: 0005_multi_currency
Create Date: 2026-12-08
"""

import sqlalchemy as sa
from alembic import op

revision = "0006_bank_connections"
down_revision = "0005_multi_currency"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "bank_connections",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("provider", sa.String(100), nullable=False),
        sa.Column("access_token", sa.Text(), nullable=False),
        sa.Column("refresh_token", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_bank_connections_user_id", "bank_connections", ["user_id"])

    op.add_column("expenses", sa.Column("external_id", sa.String(255), nullable=True))
    op.create_unique_constraint(
        "uq_expenses_user_external", "expenses", ["user_id", "external_id"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_expenses_user_external", "expenses", type_="unique")
    op.drop_column("expenses", "external_id")
    op.drop_index("ix_bank_connections_user_id", table_name="bank_connections")
    op.drop_table("bank_connections")
