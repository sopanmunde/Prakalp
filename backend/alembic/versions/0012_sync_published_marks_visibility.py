"""Sync marks_visibility records for already-published project results (C5)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa

# Keep <= 32 chars (alembic_version.version_num is VARCHAR(32) by default).
revision = "0012_sync_marks_visibility"
down_revision = "0011_rename_faculty_to_mentor"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    rows = bind.execute(
        sa.text(
            """
            SELECT DISTINCT g.department_id, g.academic_year_id
            FROM results r
            JOIN projects p ON p.id = r.project_id
            JOIN groups g ON g.id = p.group_id
            WHERE r.published_at IS NOT NULL
            """
        )
    ).fetchall()
    now = datetime.now(timezone.utc)
    for dept_id, ay_id in rows:
        existing = bind.execute(
            sa.text(
                """
                SELECT id FROM marks_visibility
                WHERE ((department_id = :d) OR (:d IS NULL AND department_id IS NULL))
                  AND ((academic_year_id = :y) OR (:y IS NULL AND academic_year_id IS NULL))
                """
            ),
            {"d": dept_id, "y": ay_id},
        ).fetchone()
        if existing:
            bind.execute(
                sa.text(
                    "UPDATE marks_visibility SET is_visible = :v, updated_at = :t WHERE id = :id"
                ),
                {"v": True, "t": now, "id": existing[0]},
            )
        else:
            bind.execute(
                sa.text(
                    """
                    INSERT INTO marks_visibility (id, department_id, academic_year_id, is_visible, updated_at)
                    VALUES (:id, :d, :y, :v, :t)
                    """
                ),
                {"id": str(uuid.uuid4()), "d": dept_id, "y": ay_id, "v": True, "t": now},
            )


def downgrade() -> None:
    # Non-destructive: do not hide already-published marks automatically on downgrade.
    return None
