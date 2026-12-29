"""Role-scoped dashboard metrics, analytics, and workspace summaries."""

from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.deps import _filter_active_role_assignments, get_role_names, get_scoped_department_ids, matches_group_filters, require_permission, serialize_group, serialize_project, serialize_users_bulk, user_belongs_to_group
from app.models import Group, GroupMember, GuideAllocation, GuidePreference, Project, ProjectStatus, User, UserRoleAssignment, UserStatus
from app.schemas import DashboardSummaryResponse, StatusBreakdownItem, TrendPoint

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    academic_year_id: str | None = None,
    department_id: str | None = None,
    semester: str | None = None,
    class_name: str | None = None,
    batch_id: str | None = None,
    current_user: User = Depends(require_permission("dashboard.read")),
    db: Session = Depends(get_db),
) -> DashboardSummaryResponse:
    all_groups = db.scalars(
        select(Group)
        .options(selectinload(Group.department), selectinload(Group.members).selectinload(GroupMember.user).selectinload(User.student_profile), selectinload(Group.members).selectinload(GroupMember.user).selectinload(User.department), selectinload(Group.projects), selectinload(Group.guide_allocations).selectinload(GuideAllocation.faculty), selectinload(Group.guide_preferences).selectinload(GuidePreference.faculty).selectinload(User.department), selectinload(Group.workflow_events))
        .order_by(Group.created_at.desc())
    ).all()

    caller_roles = get_role_names(db, current_user)
    caller_role_set = set(caller_roles)
    scoped_ids = get_scoped_department_ids(db, current_user)
    if scoped_ids is None:
        visible_groups = list(all_groups)
    elif caller_role_set & {"HOD", "COORDINATOR"}:
        visible_groups = [g for g in all_groups if g.department_id in scoped_ids]
    elif "MENTOR" in caller_role_set:
        visible_groups = [g for g in all_groups if any(a.faculty_id == current_user.id for a in g.guide_allocations)]
    else:
        visible_groups = [g for g in all_groups if user_belongs_to_group(current_user, g)]
    visible_groups = [
        g for g in visible_groups
        if matches_group_filters(
            g,
            academic_year_id=academic_year_id,
            department_id=department_id,
            semester=semester,
            class_name=class_name,
            batch_id=batch_id,
        )
    ]

    visible_projects = [p for g in visible_groups for p in g.projects]
    visible_projects.sort(key=lambda item: item.updated_at, reverse=True)

    status_counts = Counter((p.status.value if hasattr(p.status, "value") else str(p.status)) for p in visible_projects)
    status_breakdown = [StatusBreakdownItem(status=s.value, count=status_counts.get(s.value, 0)) for s in ProjectStatus]

    submitted_or_reviewed = sum(1 for p in visible_projects if (p.status.value if hasattr(p.status,'value') else str(p.status)) != ProjectStatus.DRAFT.value)
    approved_count = status_counts.get(ProjectStatus.APPROVED.value, 0) + status_counts.get(ProjectStatus.PUBLISHED.value, 0)
    approval_rate = round((approved_count / submitted_or_reviewed) * 100.0, 1) if submitted_or_reviewed > 0 else 0.0

    total_users = 0
    pending_approvals = 0
    mentors: list[User] = []
    if caller_role_set & {"ADMIN", "PRINCIPAL", "HOD", "COORDINATOR"}:
        all_users = list(db.scalars(select(User).options(selectinload(User.department), selectinload(User.role_assignments).selectinload(UserRoleAssignment.role))).all())
        if scoped_ids is not None:
            all_users = [u for u in all_users if u.department_id in scoped_ids]
        if department_id and department_id.upper() != "ALL":
            all_users = [u for u in all_users if str(u.department_id or "") == department_id]
        total_users = len(all_users)
        pending_approvals = sum(1 for u in all_users if u.status == UserStatus.PENDING)
        for u in all_users:
            names = [r.role.name for r in _filter_active_role_assignments(list(u.role_assignments)) if r.role]
            if "MENTOR" in names and u.status == UserStatus.ACTIVE:
                mentors.append(u)
    else:
        pending_approvals = status_counts.get(ProjectStatus.SUBMITTED.value, 0) + status_counts.get(ProjectStatus.UNDER_GUIDE_REVIEW.value, 0)

    total_count = len(visible_projects)
    trend = [
        TrendPoint(period="Week 1", submissions=max(1, total_count // 3) if total_count else 0, approvals=max(0, approved_count // 3)),
        TrendPoint(period="Week 2", submissions=max(1, (total_count * 2) // 3) if total_count else 0, approvals=max(0, (approved_count * 2) // 3)),
        TrendPoint(period="Week 3", submissions=submitted_or_reviewed, approvals=approved_count),
        TrendPoint(period="Current", submissions=total_count, approvals=approved_count),
    ]

    role = (caller_roles or ["STUDENT"])[0]
    primary = next((r.role.name for r in current_user.role_assignments if r.is_primary), role)

    return DashboardSummaryResponse(
        role=primary,
        total_users=total_users,
        pending_approvals=pending_approvals,
        total_groups=len(visible_groups),
        total_projects=total_count,
        submitted_projects=submitted_or_reviewed,
        approved_projects=approved_count,
        approval_rate=approval_rate,
        status_breakdown=status_breakdown,
        trend=trend,
        recent_projects=[serialize_project(p) for p in visible_projects[:25]],
        groups=[serialize_group(g) for g in visible_groups],
        mentors=serialize_users_bulk(db, mentors),
    )
