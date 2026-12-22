"""Add divisions, email_otps, department group size bounds, project public_request_status, and connect request/consent tables.

Revision ID: 0006_cpms_complete_workflow
Revises: 0005_cpms_erp_reviews_queries
Create Date: 2026-12-18
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_cpms_complete_workflow"
down_revision: Union[str, None] = "0005_cpms_erp_reviews_queries"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _table_exists(insp, name: str) -> bool:
    return name in insp.get_table_names()


def _col_exists(insp, table: str, col: str) -> bool:
    return any(c["name"] == col for c in insp.get_columns(table))


def upgrade() -> None:
    bind = op.get_bind()
    insp = sa.inspect(bind)

    if not _col_exists(insp, "departments", "min_group_size"):
        op.add_column("departments", sa.Column("min_group_size", sa.Integer(), nullable=False, server_default="1"))
    if not _col_exists(insp, "departments", "max_group_size"):
        op.add_column("departments", sa.Column("max_group_size", sa.Integer(), nullable=False, server_default="4"))

    if not _col_exists(insp, "projects", "public_request_status"):
        op.add_column("projects", sa.Column("public_request_status", sa.String(length=32), nullable=False, server_default="NONE"))
    if not _col_exists(insp, "projects", "public_requested_by"):
        op.add_column("projects", sa.Column("public_requested_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))
    if not _col_exists(insp, "projects", "public_guide_approved_by"):
        op.add_column("projects", sa.Column("public_guide_approved_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))
    if not _col_exists(insp, "projects", "public_hod_approved_by"):
        op.add_column("projects", sa.Column("public_hod_approved_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))

    if not _table_exists(insp, "divisions"):
        op.create_table(
            "divisions",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("department_id", sa.Uuid(), sa.ForeignKey("departments.id", ondelete="CASCADE"), nullable=False),
            sa.Column("batch_id", sa.Uuid(), sa.ForeignKey("batches.id", ondelete="CASCADE"), nullable=True),
            sa.Column("name", sa.String(length=16), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("department_id", "batch_id", "name", name="uq_division_dept_batch_name"),
        )

    if not _table_exists(insp, "email_otps"):
        op.create_table(
            "email_otps",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("code", sa.String(length=12), nullable=False),
            sa.Column("purpose", sa.String(length=32), nullable=False, server_default="REGISTER"),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if not _table_exists(insp, "project_connect_requests"):
        op.create_table(
            "project_connect_requests",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("project_id", sa.Uuid(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
            sa.Column("requester_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("requester_name", sa.String(length=160), nullable=False),
            sa.Column("requester_email", sa.String(length=255), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="PENDING"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    if not _table_exists(insp, "project_connect_consents"):
        op.create_table(
            "project_connect_consents",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("request_id", sa.Uuid(), sa.ForeignKey("project_connect_requests.id", ondelete="CASCADE"), nullable=False),
            sa.Column("student_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("consented", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("shared_fields", sa.JSON(), nullable=True),
            sa.Column("consented_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("request_id", "student_id", name="uq_connect_consent_student"),
        )


def downgrade() -> None:
    op.drop_table("project_connect_consents")
    op.drop_table("project_connect_requests")
    op.drop_table("email_otps")
    op.drop_table("divisions")
    op.drop_column("projects", "public_hod_approved_by")
    op.drop_column("projects", "public_guide_approved_by")
    op.drop_column("projects", "public_requested_by")
    op.drop_column("projects", "public_request_status")
    op.drop_column("departments", "max_group_size")
    op.drop_column("departments", "min_group_size")
