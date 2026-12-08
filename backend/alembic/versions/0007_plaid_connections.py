"""Bank sync moves from TrueLayer to Plaid: item id and sync cursor on bank connections.

Plaid access tokens don't expire, so refresh_token and expires_at go. Connections saved
for TrueLayer can't be used with Plaid, so they are removed (bank sync was never switched
on, so there are none on the live site). Expenses already synced are kept.

Revision ID: 0007_plaid_connections
Revises: 0006_bank_connections
Create Date: 2026-12-08
"""

import sqlalchemy as sa
from alembic import op

revision = "0007_plaid_connections"
down_revision = "0006_bank_connections"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DELETE FROM bank_connections")
    op.add_column("bank_connections", sa.Column("item_id", sa.String(100), nullable=False))
    op.add_column("bank_connections", sa.Column("sync_cursor", sa.Text(), nullable=True))
    op.drop_column("bank_connections", "refresh_token")
    op.drop_column("bank_connections", "expires_at")


def downgrade() -> None:
    op.execute("DELETE FROM bank_connections")
    op.add_column(
        "bank_connections",
        sa.Column(
            "expires_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.alter_column("bank_connections", "expires_at", server_default=None)
    op.add_column("bank_connections", sa.Column("refresh_token", sa.Text(), nullable=True))
    op.drop_column("bank_connections", "sync_cursor")
    op.drop_column("bank_connections", "item_id")
