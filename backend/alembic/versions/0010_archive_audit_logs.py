"""Add archived markers to audit_logs for non-destructive retention cleanup."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0010_archive_audit_logs"
down_revision = "0009_login_rate_limits"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    cols = {c["name"] for c in sa.inspect(bind).get_columns("audit_logs")}
    if "archived" not in cols:
        op.add_column("audit_logs", sa.Column("archived", sa.Boolean(), nullable=False, server_default=sa.text("false")))
    if "archived_at" not in cols:
        op.add_column("audit_logs", sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("audit_logs", "archived_at")
    op.drop_column("audit_logs", "archived")
