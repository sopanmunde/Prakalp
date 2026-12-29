"""Rename the FACULTY role to MENTOR in roles, role_permissions, and user_roles."""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

# Keep <= 32 chars (alembic_version.version_num is VARCHAR(32) by default).
revision = "0011_rename_faculty_to_mentor"
down_revision = "0010_archive_audit_logs"
branch_labels = None
depends_on = None


def _rename_or_merge_role(bind: sa.Connection, old_name: str, new_name: str, new_description: str) -> None:
    old_row = bind.execute(sa.text("SELECT id FROM roles WHERE name = :n"), {"n": old_name}).fetchone()
    if old_row is None:
        return
    old_id = old_row[0]

    new_row = bind.execute(sa.text("SELECT id FROM roles WHERE name = :n"), {"n": new_name}).fetchone()
    if new_row is None:
        bind.execute(
            sa.text("UPDATE roles SET name = :new_name, description = :desc WHERE id = :old_id"),
            {"new_name": new_name, "desc": new_description, "old_id": old_id},
        )
        return

    new_id = new_row[0]

    # Merge role_permissions without violating uq_role_permission.
    existing_new_perms = {
        r[0]
        for r in bind.execute(
            sa.text("SELECT permission_id FROM role_permissions WHERE role_id = :rid"),
            {"rid": new_id},
        ).fetchall()
    }
    old_perms = bind.execute(
        sa.text("SELECT id, permission_id FROM role_permissions WHERE role_id = :rid"),
        {"rid": old_id},
    ).fetchall()
    for rp_id, perm_id in old_perms:
        if perm_id in existing_new_perms:
            bind.execute(sa.text("DELETE FROM role_permissions WHERE id = :id"), {"id": rp_id})
        else:
            bind.execute(
                sa.text("UPDATE role_permissions SET role_id = :new_id WHERE id = :id"),
                {"new_id": new_id, "id": rp_id},
            )

    # Merge user_roles without violating uq_user_role_dept or uq_user_primary_role.
    existing_new_assignments: dict[tuple[object, object], tuple[object, bool, object]] = {
        (row[1], row[2]): (row[0], bool(row[3]), row[4])
        for row in bind.execute(
            sa.text("SELECT id, user_id, department_id, is_primary, valid_to FROM user_roles WHERE role_id = :rid"),
            {"rid": new_id},
        ).fetchall()
    }
    old_assignments = bind.execute(
        sa.text("SELECT id, user_id, department_id, is_primary, valid_to FROM user_roles WHERE role_id = :rid"),
        {"rid": old_id},
    ).fetchall()
    for ur_id, user_id, dept_id, is_primary, valid_to in old_assignments:
        key = (user_id, dept_id)
        if key in existing_new_assignments:
            target_id, target_primary, target_valid_to = existing_new_assignments[key]
            bind.execute(sa.text("DELETE FROM user_roles WHERE id = :id"), {"id": ur_id})
            if valid_to is None and target_valid_to is not None:
                bind.execute(
                    sa.text("UPDATE user_roles SET valid_to = NULL WHERE id = :id"),
                    {"id": target_id},
                )
            if bool(is_primary) and not target_primary:
                bind.execute(
                    sa.text("UPDATE user_roles SET is_primary = :p WHERE id = :id"),
                    {"p": True, "id": target_id},
                )
        else:
            bind.execute(
                sa.text("UPDATE user_roles SET role_id = :new_id WHERE id = :id"),
                {"new_id": new_id, "id": ur_id},
            )

    bind.execute(sa.text("DELETE FROM roles WHERE id = :id"), {"id": old_id})


def upgrade() -> None:
    bind = op.get_bind()
    _rename_or_merge_role(bind, "FACULTY", "MENTOR", "Mentor role")


def downgrade() -> None:
    bind = op.get_bind()
    _rename_or_merge_role(bind, "MENTOR", "FACULTY", "Faculty role")
