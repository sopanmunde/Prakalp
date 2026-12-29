"""Project proposals, PDF uploads/downloads, duplicate detection, visibility, and review workflow."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.email_service import send_email_notification
from app.deps import (
    assert_department_scope,
    get_current_user,
    get_scoped_department_ids,
    get_user_primary_group,
    matches_group_filters,
    record_audit,
    require_permission,
    serialize_project,
    user_belongs_to_group,
    user_has_permission,
    user_has_role,
)
from app.models import (
    Group,
    GroupMember,
    GroupStatus,
    Notification,
    NotificationStatus,
    Project,
    ProjectConnectConsent,
    ProjectConnectRequest,
    ProjectStatus,
    SystemSetting,
    User,
    WorkflowEvent,
)
from app.rbac import GLOBAL_SCOPE_ROLES
from app.schemas import (
    ProjectConnectConsentOut,
    ProjectConnectConsentRequest,
    ProjectConnectCreateRequest,
    ProjectConnectRequestOut,
    ProjectCreateRequest,
    ProjectPublic,
    ProjectReviewRequest,
    ProjectUpdateRequest,
)

router = APIRouter(prefix="/projects", tags=["projects"])

UPLOAD_ROOT = Path(__file__).resolve().parents[2] / "uploads" / "proposals"


class DuplicateOverrideRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.strip().lower()).strip()


def _get_proposal_config(db: Session) -> dict:
    setting = db.scalar(select(SystemSetting).where(SystemSetting.key == "proposal_config"))
    val = setting.value if setting and isinstance(setting.value, dict) else {}
    return {
        "min_proposals": int(val.get("min_proposals", 3)),
        "max_proposals": int(val.get("max_proposals", 3)),
        "max_pdf_size_kb": int(val.get("max_pdf_size_kb", 200)),
        "edit_window_hours": int(val.get("edit_window_hours", 48)),
    }


def _load_project_or_404(db: Session, project_id: uuid.UUID) -> Project:
    stmt = (
        select(Project)
        .options(
            selectinload(Project.group).selectinload(Group.department),
            selectinload(Project.group).selectinload(Group.members),
            selectinload(Project.group).selectinload(Group.guide_allocations),
        )
        .where(Project.id == project_id)
        .execution_options(populate_existing=True)
    )
    project = db.scalar(stmt)
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return project


def _assert_student_leader(db: Session, user: User, project: Project) -> None:
    if not user_has_role(db, user, "STUDENT") or not project.group or not user_belongs_to_group(user, project.group):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    if project.group.leader_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the group leader can modify this project.")
    if project.group.status == GroupStatus.SUBMITTED and project.group.edit_deadline is not None:
        deadline = project.group.edit_deadline
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=timezone.utc)
        if _utcnow() > deadline:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Editing window has expired.")


def _assert_project_read_access(db: Session, user: User, project: Project) -> None:
    visibility = getattr(project, "visibility", "PRIVATE") or "PRIVATE"
    if visibility == "PUBLIC":
        return
    if user_has_role(db, user, *GLOBAL_SCOPE_ROLES):
        return
    if project.group:
        if user_has_role(db, user, "HOD", "COORDINATOR"):
            scoped_ids = get_scoped_department_ids(db, user)
            if scoped_ids is None or (project.group.department_id in scoped_ids):
                return
        if user_has_role(db, user, "MENTOR") and any(a.faculty_id == user.id for a in project.group.guide_allocations):
            return
        if user_has_role(db, user, "STUDENT") and user_belongs_to_group(user, project.group):
            return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This proposal is Private. You do not have permission to view it.")


@router.get("/public", response_model=list[ProjectPublic])
def list_public_projects(
    q: str | None = None,
    department_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProjectPublic]:
    stmt = (
        select(Project)
        .options(
            selectinload(Project.group).selectinload(Group.department),
            selectinload(Project.group).selectinload(Group.members),
            selectinload(Project.group).selectinload(Group.guide_allocations),
        )
        .where(Project.visibility == "PUBLIC")
        .order_by(Project.updated_at.desc())
    )
    projects = list(db.scalars(stmt).all())
    if department_id:
        projects = [p for p in projects if p.group and p.group.department_id == department_id]
    if q:
        ql = q.strip().lower()
        projects = [p for p in projects if ql in p.title.lower() or ql in p.abstract.lower() or (p.domain and ql in p.domain.lower())]
    limit = min(max(limit, 1), 200)
    offset = max(offset, 0)
    return [serialize_project(p) for p in projects[offset : offset + limit]]


@router.get("/duplicates", response_model=list[ProjectPublic])
def list_duplicate_topics(title: str, limit: int = 20, current_user: User = Depends(require_permission("projects.read")), db: Session = Depends(get_db)) -> list[ProjectPublic]:
    stmt = (
        select(Project)
        .options(
            selectinload(Project.group).selectinload(Group.department),
            selectinload(Project.group).selectinload(Group.members),
            selectinload(Project.group).selectinload(Group.guide_allocations),
        )
        .order_by(Project.created_at.desc())
    )
    projects = list(db.scalars(stmt).all())
    scoped_ids = get_scoped_department_ids(db, current_user)
    if scoped_ids is not None:
        projects = [p for p in projects if p.group and p.group.department_id in scoped_ids]
    needle = _normalize_title(title)
    matches = []
    for p in projects:
        norm = _normalize_title(p.title)
        if needle and (needle == norm or needle in norm or norm in needle):
            matches.append(p)
    return [serialize_project(p) for p in matches[: min(max(limit, 1), 100)]]


@router.get("", response_model=list[ProjectPublic])
def list_projects(
    status: str | None = None,
    q: str | None = None,
    academic_year_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    semester: str | None = None,
    class_name: str | None = None,
    batch_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
    current_user: User = Depends(require_permission("projects.read")),
    db: Session = Depends(get_db),
) -> list[ProjectPublic]:
    stmt = (
        select(Project)
        .options(
            selectinload(Project.group).selectinload(Group.department),
            selectinload(Project.group).selectinload(Group.members),
            selectinload(Project.group).selectinload(Group.guide_allocations),
        )
        .order_by(Project.created_at.desc())
    )
    projects = list(db.scalars(stmt).all())
    scoped_ids = get_scoped_department_ids(db, current_user)
    if scoped_ids is None:
        visible = projects
    elif user_has_role(db, current_user, "HOD", "COORDINATOR"):
        visible = [p for p in projects if p.group and p.group.department_id in scoped_ids]
    elif user_has_role(db, current_user, "MENTOR"):
        visible = [p for p in projects if p.group and any(a.faculty_id == current_user.id for a in p.group.guide_allocations)]
    else:
        visible = [p for p in projects if p.group and user_belongs_to_group(current_user, p.group)]
    if any((academic_year_id, department_id, semester, class_name, batch_id)):
        visible = [
            p for p in visible
            if p.group and matches_group_filters(
                p.group,
                academic_year_id=academic_year_id,
                department_id=department_id,
                semester=semester,
                class_name=class_name,
                batch_id=batch_id,
            )
        ]
    if status:
        visible = [p for p in visible if (p.status.value if hasattr(p.status, "value") else str(p.status)) == status]
    if q:
        ql = q.lower()
        visible = [p for p in visible if ql in p.title.lower() or ql in p.abstract.lower()]
    limit = min(max(limit, 1), 200)
    offset = max(offset, 0)
    return [serialize_project(p) for p in visible[offset : offset + limit]]


@router.get("/{project_id}", response_model=ProjectPublic)
def get_project(project_id: uuid.UUID, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> ProjectPublic:
    project = _load_project_or_404(db, project_id)
    _assert_project_read_access(db, current_user, project)
    return serialize_project(project)


@router.post("", response_model=ProjectPublic, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreateRequest, current_user: User = Depends(require_permission("projects.create")), db: Session = Depends(get_db)) -> ProjectPublic:
    if not user_has_role(db, current_user, "STUDENT"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only students can create project proposals.")
    if payload.group_id is not None:
        group = db.scalar(select(Group).options(selectinload(Group.members), selectinload(Group.projects)).where(Group.id == payload.group_id))
        if not group:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Group not found.")
        if not user_belongs_to_group(current_user, group):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only add projects to your own group.")
    else:
        group = get_user_primary_group(db, current_user)
        if not group:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Create or join a student group before adding project proposals.")
    if group.leader_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the group leader can create project proposals.")
    g_status = group.status.value if hasattr(group.status, "value") else str(group.status)
    if g_status not in {"DRAFT", "APPROVED"}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Proposals cannot be added in the current group state.")

    cfg = _get_proposal_config(db)
    existing_projects = list(db.scalars(select(Project).where(Project.group_id == group.id)).all())
    if len(existing_projects) >= cfg["max_proposals"]:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"A group can have at most {cfg['max_proposals']} project proposals.")

    project = Project(
        group_id=group.id,
        title=payload.title.strip(),
        abstract=payload.abstract.strip(),
        domain=payload.domain,
        preference_order=payload.preference_order,
        visibility=payload.visibility,
        status=ProjectStatus.DRAFT,
    )
    db.add(project)
    db.flush()
    record_audit(db, actor_id=current_user.id, action="PROJECT_CREATED", target_type="project", target_id=str(project.id), details=f"Added project '{project.title}'", new_value={"status": project.status.value, "preference_order": project.preference_order, "visibility": project.visibility})
    db.commit()
    return serialize_project(_load_project_or_404(db, project.id))


@router.patch("/{project_id}", response_model=ProjectPublic)
def update_project(project_id: uuid.UUID, payload: ProjectUpdateRequest, current_user: User = Depends(require_permission("projects.update")), db: Session = Depends(get_db)) -> ProjectPublic:
    project = _load_project_or_404(db, project_id)
    _assert_student_leader(db, current_user, project)
    if project.status not in {ProjectStatus.DRAFT, ProjectStatus.SUBMITTED, ProjectStatus.CHANGES_REQUESTED}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Project can only be edited in DRAFT, SUBMITTED (within deadline), or CHANGES_REQUESTED status.")

    old = {"title": project.title, "abstract": project.abstract, "domain": project.domain, "visibility": project.visibility, "preference_order": project.preference_order}
    if payload.title is not None:
        project.title = payload.title.strip()
    if payload.abstract is not None:
        project.abstract = payload.abstract.strip()
    if payload.domain is not None:
        project.domain = payload.domain
    if payload.preference_order is not None:
        project.preference_order = payload.preference_order
    if payload.visibility is not None:
        project.visibility = payload.visibility
    record_audit(db, actor_id=current_user.id, action="PROJECT_UPDATED", target_type="project", target_id=str(project.id), old_value=old, new_value={"title": project.title, "abstract": project.abstract, "domain": project.domain, "visibility": project.visibility, "preference_order": project.preference_order})
    db.commit()
    return serialize_project(_load_project_or_404(db, project.id))


@router.post("/{project_id}/pdf", response_model=ProjectPublic)
async def upload_proposal_pdf(
    project_id: uuid.UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(require_permission("projects.update")),
    db: Session = Depends(get_db),
) -> ProjectPublic:
    project = _load_project_or_404(db, project_id)
    _assert_student_leader(db, current_user, project)

    filename = Path(file.filename or "proposal.pdf").name
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only PDF files (.pdf) are allowed.")
    if file.content_type and file.content_type not in {"application/pdf", "application/x-pdf", "application/octet-stream"}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid MIME type. Upload a valid PDF file.")

    data = await file.read()
    if not data.startswith(b"%PDF-"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File signature check failed. File is not a valid PDF.")

    cfg = _get_proposal_config(db)
    max_bytes = cfg["max_pdf_size_kb"] * 1024
    if len(data) > max_bytes:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=f"PDF exceeds maximum allowed size of {cfg['max_pdf_size_kb']} KB.")

    UPLOAD_ROOT.mkdir(parents=True, exist_ok=True)
    safe_name = f"{project.id}.pdf"
    dest = UPLOAD_ROOT / safe_name
    dest.write_bytes(data)

    project.pdf_file_name = filename
    project.pdf_file_path = str(dest)
    project.pdf_file_size = len(data)
    project.pdf_mime_type = "application/pdf"
    project.pdf_uploaded_at = _utcnow()

    record_audit(db, actor_id=current_user.id, action="PROPOSAL_PDF_UPLOADED", target_type="project", target_id=str(project.id), new_value={"file_name": filename, "size": len(data)})
    db.commit()
    return serialize_project(_load_project_or_404(db, project.id))


@router.get("/{project_id}/pdf")
def download_proposal_pdf(
    project_id: uuid.UUID,
    download: bool = Query(False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _load_project_or_404(db, project_id)
    _assert_project_read_access(db, current_user, project)
    if not project.pdf_file_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No PDF uploaded for this proposal.")
    file_path = Path(project.pdf_file_path)
    if not file_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proposal PDF file is missing on server.")
    disposition = "attachment" if download else "inline"
    safe_download_name = Path(project.pdf_file_name or f"proposal-{project.id}.pdf").name
    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        headers={"Content-Disposition": f'{disposition}; filename="{safe_download_name}"'},
    )


@router.post("/{project_id}/duplicate-override", response_model=ProjectPublic)
def override_duplicate_warning(
    project_id: uuid.UUID,
    payload: DuplicateOverrideRequest,
    current_user: User = Depends(require_permission("projects.select")),
    db: Session = Depends(get_db),
) -> ProjectPublic:
    if not user_has_role(db, current_user, "COORDINATOR"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only Coordinator can override duplicate warnings.")
    project = _load_project_or_404(db, project_id)
    if project.group:
        assert_department_scope(db, current_user, project.group.department_id)
    project.duplicate_override_reason = payload.reason.strip()
    record_audit(db, actor_id=current_user.id, action="DUPLICATE_OVERRIDE", target_type="project", target_id=str(project.id), details=payload.reason.strip())
    db.commit()
    return serialize_project(_load_project_or_404(db, project.id))


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: uuid.UUID, current_user: User = Depends(require_permission("projects.update")), db: Session = Depends(get_db)) -> Response:
    project = _load_project_or_404(db, project_id)
    _assert_student_leader(db, current_user, project)
    if project.status not in {ProjectStatus.DRAFT, ProjectStatus.CHANGES_REQUESTED}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only draft or change-requested projects can be deleted.")
    old = {"title": project.title, "status": project.status.value}
    db.delete(project)
    record_audit(db, actor_id=current_user.id, action="PROJECT_DELETED", target_type="project", target_id=str(project_id), old_value=old)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{project_id}/submit", response_model=ProjectPublic)
def submit_project(project_id: uuid.UUID, current_user: User = Depends(require_permission("projects.submit")), db: Session = Depends(get_db)) -> ProjectPublic:
    project = _load_project_or_404(db, project_id)
    _assert_student_leader(db, current_user, project)
    if project.status not in {ProjectStatus.DRAFT, ProjectStatus.CHANGES_REQUESTED}:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only draft or change-requested projects can be submitted.")
    old = project.status.value
    project.status = ProjectStatus.SUBMITTED
    record_audit(db, actor_id=current_user.id, action="PROJECT_SUBMITTED", target_type="project", target_id=str(project.id), old_value={"status": old}, new_value={"status": project.status.value})
    db.commit()
    return serialize_project(_load_project_or_404(db, project.id))


@router.post("/{project_id}/lock", response_model=ProjectPublic)
def lock_project(project_id: uuid.UUID, current_user: User = Depends(require_permission("projects.review")), db: Session = Depends(get_db)) -> ProjectPublic:
    if not user_has_role(db, current_user, "HOD"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the HOD can lock approved projects.")
    project = _load_project_or_404(db, project_id)
    if not project.group or not project.group.department_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Project department is not configured.")
    assert_department_scope(db, current_user, project.group.department_id)
    if project.status != ProjectStatus.APPROVED:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only approved projects can be locked.")
    old = project.status.value
    project.status = ProjectStatus.LOCKED
    record_audit(db, actor_id=current_user.id, action="PROJECT_LOCKED", target_type="project", target_id=str(project.id), old_value={"status": old}, new_value={"status": project.status.value})
    db.commit()
    return serialize_project(_load_project_or_404(db, project.id))


@router.post("/{project_id}/review", response_model=ProjectPublic)
def review_project(project_id: uuid.UUID, payload: ProjectReviewRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> ProjectPublic:
    project = _load_project_or_404(db, project_id)
    target = payload.status
    old = project.status.value
    now = _utcnow()

    is_assigned_guide = bool(project.group and any(a.faculty_id == current_user.id for a in project.group.guide_allocations))
    audit_action = "PROJECT_REVIEWED"

    if (
        project.status in {ProjectStatus.SUBMITTED, ProjectStatus.UNDER_GUIDE_REVIEW}
        and is_assigned_guide
        and user_has_permission(db, current_user, "projects.review")
        and target in {ProjectStatus.UNDER_GUIDE_REVIEW.value, ProjectStatus.CHANGES_REQUESTED.value, ProjectStatus.HOD_REVIEW.value}
    ):
        if target == ProjectStatus.CHANGES_REQUESTED.value and (not payload.review_notes or not payload.review_notes.strip()):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A comment is required when requesting changes.")
        project.status = ProjectStatus(target)
        project.guide_comment = payload.review_notes
        project.guide_reviewed_at = now
        if project.status == ProjectStatus.HOD_REVIEW:
            project.guide_approved_by = current_user.id
            project.guide_decision = "RECOMMENDED"
            project.group.workflow_stage = "HOD Review"
            audit_action = "GUIDE_RECOMMENDED"
        elif project.status == ProjectStatus.CHANGES_REQUESTED:
            project.guide_decision = "CHANGES_REQUESTED"
            project.group.workflow_stage = "Guide Review"
            project.group.final_decision = "Changes Requested"
            audit_action = "GUIDE_CHANGES_REQUESTED"
        else:
            project.guide_decision = "IN_REVIEW"
            project.group.workflow_stage = "Guide Review"
            audit_action = "GUIDE_REVIEW_STARTED"
        for m in project.group.members:
            if m.user_id:
                db.add(Notification(user_id=m.user_id, title="Faculty Guide Review Updated", body=f"Guide marked '{project.title}' as {target.replace('_', ' ')}."))
        db.add(WorkflowEvent(group_id=project.group.id, project_id=project.id, actor_id=current_user.id, stage="Faculty Review", action=target, comment=payload.review_notes))

    elif user_has_role(db, current_user, "HOD") and user_has_permission(db, current_user, "projects.review"):
        if not project.group or not project.group.department_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Project department is not configured.")
        assert_department_scope(db, current_user, project.group.department_id)
        if target == ProjectStatus.PUBLISHED.value:
            if project.status != ProjectStatus.LOCKED:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Project must be locked before publish.")
            project.status = ProjectStatus.PUBLISHED
            audit_action = "PROJECT_PUBLISHED"
        elif target in {ProjectStatus.APPROVED.value, ProjectStatus.CHANGES_REQUESTED.value}:
            if project.status != ProjectStatus.HOD_REVIEW:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Project must be in HOD review.")
            project.status = ProjectStatus(target)
            project.hod_decision = target
            project.hod_comment = payload.review_notes
            project.hod_reviewed_at = now
            if project.status == ProjectStatus.APPROVED:
                project.hod_approved_by = current_user.id
                project.group.workflow_stage = "Completed"
                project.group.final_decision = "Approved"
                audit_action = "HOD_FINAL_APPROVED"
            else:
                project.group.final_decision = "Changes Requested"
                audit_action = "HOD_CHANGES_REQUESTED"
        else:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid HOD action.")
        db.add(WorkflowEvent(group_id=project.group.id, project_id=project.id, actor_id=current_user.id, stage="HOD Final Approval", action=target, comment=payload.review_notes))

    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You cannot review this project.")

    record_audit(db, actor_id=current_user.id, action=audit_action, target_type="project", target_id=str(project.id), old_value={"status": old}, new_value={"status": project.status.value, "notes": payload.review_notes})
    db.commit()
    return serialize_project(_load_project_or_404(db, project.id))


class PublicVisibilityActionIn(BaseModel):
    action: str = Field(..., pattern="^(PROPOSE|GUIDE_APPROVE|HOD_APPROVE|REJECT)$")
    reason: str | None = Field(default=None, max_length=500)


@router.post("/{project_id}/request-public", response_model=ProjectPublic)
def request_or_approve_public_visibility(
    project_id: uuid.UUID,
    payload: PublicVisibilityActionIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectPublic:
    project = _load_project_or_404(db, project_id)
    now = _utcnow()
    action = payload.action
    if action == "PROPOSE":
        _assert_student_leader(db, current_user, project)
        project.public_request_status = "PENDING_GUIDE"
        project.public_requested_by = current_user.id
        project.public_requested_at = now
        audit_action = "PUBLIC_VISIBILITY_PROPOSED"
    elif action == "GUIDE_APPROVE":
        if not project.group or not any(a.faculty_id == current_user.id for a in project.group.guide_allocations):
            raise HTTPException(status_code=403, detail="Only assigned Faculty Guide can approve public showcase request.")
        project.public_guide_approved_by = current_user.id
        project.public_request_status = "PENDING_HOD"
        audit_action = "PUBLIC_VISIBILITY_GUIDE_APPROVED"
    elif action == "HOD_APPROVE":
        if not user_has_role(db, current_user, "HOD") or not project.group:
            raise HTTPException(status_code=403, detail="Only department HOD can finalize public showcase.")
        assert_department_scope(db, current_user, project.group.department_id)
        if not project.public_guide_approved_by:
            raise HTTPException(status_code=400, detail="Faculty Guide approval is required before HOD approval.")
        project.public_hod_approved_by = current_user.id
        project.public_request_status = "APPROVED"
        project.visibility = "PUBLIC"
        audit_action = "PUBLIC_VISIBILITY_HOD_APPROVED"
    else:
        if not (user_has_role(db, current_user, "HOD", "MENTOR") and project.group):
            raise HTTPException(status_code=403, detail="Only Guide or HOD can reject public showcase request.")
        project.public_request_status = "REJECTED"
        audit_action = "PUBLIC_VISIBILITY_REJECTED"

    record_audit(
        db,
        actor_id=current_user.id,
        action=audit_action,
        target_type="project",
        target_id=str(project.id),
        new_value={"public_request_status": project.public_request_status, "reason": payload.reason},
    )
    db.commit()
    return serialize_project(_load_project_or_404(db, project.id))


def _serialize_connect_request(db: Session, req: ProjectConnectRequest, viewer: User) -> ProjectConnectRequestOut:
    proj = db.get(Project, req.project_id)
    requester = db.get(User, req.requester_id)
    is_group_member = bool(proj and proj.group and user_belongs_to_group(viewer, proj.group))
    consents = list(
        db.scalars(
            select(ProjectConnectConsent).where(ProjectConnectConsent.connect_request_id == req.id)
        ).all()
    )
    consent_out: list[ProjectConnectConsentOut] = []
    for c in consents:
        stu = db.get(User, c.student_id)
        if is_group_member or c.consented:
            consent_out.append(
                ProjectConnectConsentOut(
                    student_id=c.student_id,
                    student_name=stu.full_name if stu else "Student",
                    consented=c.consented,
                    shared_fields=c.shared_fields or [],
                    student_email=(stu.email if (c.consented and "email" in (c.shared_fields or []) and stu) else None),
                    student_phone=(stu.phone if (c.consented and "phone" in (c.shared_fields or []) and stu) else None),
                    consented_at=c.consented_at,
                )
            )
    return ProjectConnectRequestOut(
        id=req.id,
        project_id=req.project_id,
        project_title=proj.title if proj else "Project",
        requester_id=req.requester_id,
        requester_name=requester.full_name if requester else "User",
        message=req.message,
        status=req.status,
        created_at=req.created_at,
        consents=consent_out,
    )


@router.post("/{project_id}/connect-requests", response_model=ProjectConnectRequestOut, status_code=status.HTTP_201_CREATED)
def create_connect_request(
    project_id: uuid.UUID,
    payload: ProjectConnectCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectConnectRequestOut:
    project = _load_project_or_404(db, project_id)
    if (project.visibility or "").upper() != "PUBLIC":
        raise HTTPException(status_code=403, detail="Connect requests are only allowed on public showcase projects.")
    req = ProjectConnectRequest(
        project_id=project.id,
        requester_id=current_user.id,
        message=payload.message.strip(),
        status="PENDING",
    )
    db.add(req)
    db.flush()
    if project.group:
        for gm in project.group.members:
            if gm.user_id:
                db.add(ProjectConnectConsent(connect_request_id=req.id, student_id=gm.user_id, consented=False, shared_fields=[]))
                db.add(
                    Notification(
                        user_id=gm.user_id,
                        title=f"New Connect Request: {project.title}",
                        body=f"{current_user.full_name} wants to connect regarding your public project '{project.title}'. Review and choose whether to share your contact details.",
                        status=NotificationStatus.UNREAD,
                    )
                )
                u = db.get(User, gm.user_id)
                if u and u.email:
                    send_email_notification(
                        u.email,
                        f"Prakalp Connect Request: {project.title}",
                        f"Hello {u.full_name},\n\n{current_user.full_name} sent a connect request on your public project '{project.title}'. You can approve or decline sharing your details in Prakalp.",
                    )
    record_audit(
        db,
        actor_id=current_user.id,
        action="PROJECT_CONNECT_REQUEST_CREATED",
        target_type="project_connect_request",
        target_id=str(req.id),
        new_value={"project_id": str(project.id)},
    )
    db.commit()
    db.refresh(req)
    return _serialize_connect_request(db, req, current_user)


@router.get("/connect-requests/my", response_model=list[ProjectConnectRequestOut])
def list_my_connect_requests(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProjectConnectRequestOut]:
    my_group_ids = set(db.scalars(select(GroupMember.group_id).where(GroupMember.user_id == current_user.id)).all())
    my_project_ids = set(
        db.scalars(select(Project.id).where(Project.group_id.in_(my_group_ids))).all()
    ) if my_group_ids else set()

    all_reqs = list(db.scalars(select(ProjectConnectRequest).order_by(ProjectConnectRequest.created_at.desc())).all())
    relevant = [
        r for r in all_reqs
        if r.requester_id == current_user.id or r.project_id in my_project_ids
    ]
    return [_serialize_connect_request(db, r, current_user) for r in relevant]


@router.post("/connect-requests/{request_id}/consent", response_model=ProjectConnectRequestOut)
def submit_connect_consent(
    request_id: uuid.UUID,
    payload: ProjectConnectConsentRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectConnectRequestOut:
    req = db.get(ProjectConnectRequest, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Connect request not found.")
    consent = db.scalar(
        select(ProjectConnectConsent).where(
            ProjectConnectConsent.connect_request_id == req.id,
            ProjectConnectConsent.student_id == current_user.id,
        )
    )
    if not consent:
        raise HTTPException(status_code=403, detail="Only owning project group members can submit consent.")

    now = _utcnow()
    consent.consented = payload.consented
    consent.shared_fields = payload.shared_fields if payload.consented else []
    consent.consented_at = now

    all_consents = list(
        db.scalars(select(ProjectConnectConsent).where(ProjectConnectConsent.connect_request_id == req.id)).all()
    )
    if any(c.consented for c in all_consents):
        req.status = "PARTIALLY_APPROVED" if not all(c.consented for c in all_consents) else "APPROVED"
        requester = db.get(User, req.requester_id)
        if requester:
            db.add(
                Notification(
                    user_id=requester.id,
                    title="Connect Request Approved",
                    body=f"{current_user.full_name} consented to share selected contact details for your connect request.",
                    status=NotificationStatus.UNREAD,
                )
            )
    else:
        req.status = "DECLINED"

    record_audit(
        db,
        actor_id=current_user.id,
        action="PROJECT_CONNECT_CONSENT_RECORDED",
        target_type="project_connect_request",
        target_id=str(req.id),
        new_value={"consented": consent.consented, "shared_fields": consent.shared_fields},
    )
    db.commit()
    db.refresh(req)
    return _serialize_connect_request(db, req, current_user)
