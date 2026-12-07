"""User profile fields (title, names, occupation) and password-reset tokens.

Revision ID: 0003_profile_reset
Revises: 0002_budgets
Create Date: 2026-12-07
"""

import sqlalchemy as sa
from alembic import op

revision = "0003_profile_reset"
down_revision = "0002_budgets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("title", sa.String(10), nullable=True))
    op.add_column("users", sa.Column("first_name", sa.String(50), nullable=True))
    op.add_column("users", sa.Column("last_name", sa.String(50), nullable=True))
    op.add_column("users", sa.Column("occupation", sa.String(20), nullable=True))
    op.add_column(
        "users", sa.Column("password_changed_at", sa.DateTime(timezone=True), nullable=True)
    )

    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_password_reset_tokens_user_id", table_name="password_reset_tokens")
    op.drop_table("password_reset_tokens")
    for column in ("password_changed_at", "occupation", "last_name", "first_name", "title"):
        op.drop_column("users", column)
