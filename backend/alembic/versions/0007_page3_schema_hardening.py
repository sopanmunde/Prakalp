"""Add users.is_active, user_roles.batch_id, and password_setup_tokens table."""

from alembic import op
import sqlalchemy as sa

revision = "0007_page3_schema_hardening"
down_revision = "0006_cpms_complete_workflow"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    user_cols = {c["name"] for c in inspector.get_columns("users")}
    if "is_active" not in user_cols:
        op.add_column("users", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")))

    ur_cols = {c["name"] for c in inspector.get_columns("user_roles")}
    if "batch_id" not in ur_cols:
        op.add_column("user_roles", sa.Column("batch_id", sa.Uuid(), sa.ForeignKey("batches.id", ondelete="SET NULL"), nullable=True))

    tables = set(inspector.get_table_names())
    if "password_setup_tokens" not in tables:
        op.create_table(
            "password_setup_tokens",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("token", sa.String(length=64), unique=True, nullable=False, index=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )


def downgrade() -> None:
    op.drop_table("password_setup_tokens")
    op.drop_column("user_roles", "batch_id")
    op.drop_column("users", "is_active")
