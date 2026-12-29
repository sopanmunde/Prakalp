"""Add mentor accept/decline state columns to guide_allocations (C7)."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0013_guide_accept_decline"
down_revision = "0012_sync_published_marks_visibility"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    cols = {c["name"] for c in sa.inspect(bind).get_columns("guide_allocations")}
    if "mentor_status" not in cols:
        op.add_column(
            "guide_allocations",
            sa.Column("mentor_status", sa.String(length=16), nullable=False, server_default="PENDING"),
        )
    if "mentor_responded_at" not in cols:
        op.add_column(
            "guide_allocations",
            sa.Column("mentor_responded_at", sa.DateTime(timezone=True), nullable=True),
        )
    if "mentor_response_note" not in cols:
        op.add_column(
            "guide_allocations",
            sa.Column("mentor_response_note", sa.Text(), nullable=True),
        )
    # Existing HOD-approved guide allocations are already accepted.
    bind.execute(
        sa.text(
            "UPDATE guide_allocations SET mentor_status = 'ACCEPTED' WHERE approved_by_hod = :t"
        ),
        {"t": True},
    )


def downgrade() -> None:
    op.drop_column("guide_allocations", "mentor_response_note")
    op.drop_column("guide_allocations", "mentor_responded_at")
    op.drop_column("guide_allocations", "mentor_status")
