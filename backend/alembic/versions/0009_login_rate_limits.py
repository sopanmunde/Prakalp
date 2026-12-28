"""Add shared database-backed login rate limit table."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0009_login_rate_limits"
down_revision = "0008_hash_password_setup_tokens"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if "login_rate_limits" not in sa.inspect(bind).get_table_names():
        op.create_table(
            "login_rate_limits",
            sa.Column("rate_key", sa.String(length=255), primary_key=True),
            sa.Column("attempts", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
            sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )


def downgrade() -> None:
    op.drop_table("login_rate_limits")
