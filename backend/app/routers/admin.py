"""Admin endpoints: user provisioning, approval, and audit logs."""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.database import get_db
from app.email_service import send_email_notification
from app.deps import (
    assert_department_scope,
    get_current_user,
    get_role_names,
    get_scoped_department_ids,
    record_audit,
    require_permission,
    serialize_user,
    serialize_users_bulk,
    user_has_role,
)
from app.models import (
    AcademicYear,
    AuditLog,
    Batch,
    Department,
    Division,
    DuplicateCandidate,
    ExportLog,
    FacultyProfile,
    MarksVisibility,
    PasswordSetupToken,
    Project,
    Role,
    StudentProfile,
    SystemSetting,
    UploadBatch,
    UploadError,
    User,
    UserRoleAssignment,
    UserStatus,
)
from app.schemas import (
    AcademicYearCreateRequest,
    AcademicYearPublic,
    AdminCreateUserRequest,
    AdminUpdateUserRequest,
    AuditLogPublic,
    BatchCreateRequest,
    BatchPublic,
    BulkUserImportRequest,
    DepartmentCreateRequest,
    DepartmentGroupSizeRequest,
    DepartmentPublic,
    DivisionCreateRequest,
    DivisionPublic,
    DuplicateCandidateOut,
    DuplicateResolveRequest,
    ExportLogOut,
    FacultyProfileOut,
    FacultyProfileUpdateRequest,
    MarksVisibilityOut,
    MarksVisibilityRequest,
    MarksVisibilityUpdate,
    RetentionCleanupCandidate,
    RetentionPreviewOut,
    RetentionSettingsOut,
    UploadBatchDetailOut,
    UploadBatchOut,
    UploadErrorOut,
    UserPublic,
)
from app.routers.projects import UPLOAD_ROOT
from app.security import hash_password, hash_setup_token

router = APIRouter(prefix="/admin", tags=["admin"])


def _get_role_or_400(db: Session, role_name: str) -> Role:
    role = db.scalar(select(Role).where(Role.name == role_name))
    if not role:
        raise HTTPException(status_code=400, detail=f"Role {role_name} not found.")
    return role


def _assign_role(db: Session, user: User, role_name: str, department_id=None, *, primary: bool = True) -> None:
    role = _get_role_or_400(db, role_name)
    now = datetime.now(timezone.utc)
    if primary:
        for assignment in db.scalars(
            select(UserRoleAssignment).where(
                UserRoleAssignment.user_id == user.id,
                UserRoleAssignment.is_primary.is_(True),
                UserRoleAssignment.valid_to.is_(None),
            )
        ).all():
            assignment.is_primary = False
            if assignment.role_id != role.id or assignment.department_id != department_id:
                assignment.valid_to = now
    existing = db.scalar(
        select(UserRoleAssignment).where(
            UserRoleAssignment.user_id == user.id,
            UserRoleAssignment.role_id == role.id,
            UserRoleAssignment.department_id == department_id,
            UserRoleAssignment.valid_to.is_(None),
        )
    )
    if not existing:
        db.add(
            UserRoleAssignment(
                user_id=user.id,
                role_id=role.id,
                department_id=department_id,
                is_primary=primary,
                valid_from=now,
            )
        )
    elif primary:
        existing.is_primary = True


@router.get("/users", response_model=list[UserPublic])
def list_users(
    role: str | None = None,
    status_filter: str | None = None,
    q: str | None = None,
    department_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
    current_user: User = Depends(require_permission("users.read")),
    db: Session = Depends(get_db),
) -> list[UserPublic]:
    scoped_ids = get_scoped_department_ids(db, current_user)
    if department_id is not None and scoped_ids is not None:
        assert_department_scope(db, current_user, department_id)

    users = list(
        db.scalars(
            select(User)
            .options(
                selectinload(User.department),
                selectinload(User.role_assignments).selectinload(UserRoleAssignment.role),
            )
            .order_by(User.created_at.desc())
        ).all()
    )
    if scoped_ids is not None:
        users = [u for u in users if u.department_id in scoped_ids]
    if department_id is not None:
        users = [u for u in users if u.department_id == department_id]
    result = serialize_users_bulk(db, users)
    if role:
        result = [u for u in result if role in u.roles]
    if status_filter:
        result = [u for u in result if u.status == status_filter]
    if q:
        ql = q.lower()
        result = [u for u in result if ql in u.email.lower() or ql in u.full_name.lower()]
    limit = min(max(limit, 1), 200)
    offset = max(offset, 0)
    return result[offset : offset + limit]


@router.post("/users", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: AdminCreateUserRequest,
    current_user: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
) -> UserPublic:
    normalized_email = payload.email.lower().strip()
    if db.scalar(select(User).where(User.email == normalized_email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")
    _get_role_or_400(db, payload.role)

    try:
        status_enum = UserStatus(payload.status)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid status.")

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        status=status_enum,
        department_id=payload.department_id,
        phone=payload.phone,
        is_email_verified=True,
    )
    db.add(user)
    db.flush()
    _assign_role(db, user, payload.role, payload.department_id, primary=True)
    if payload.roll_number and payload.role == "STUDENT":
        db.add(StudentProfile(user_id=user.id, roll_number=payload.roll_number.strip(), department_id=payload.department_id))

    record_audit(
        db,
        actor_id=current_user.id,
        action="USER_CREATED_BY_ADMIN",
        target_type="user",
        target_id=str(user.id),
        old_value=None,
        new_value={"role": payload.role, "status": payload.status, "email": user.email},
        details=f"Created {user.email} as {payload.role} ({payload.status})",
    )
    db.commit()
    db.refresh(user)
    return serialize_user(db, user)


@router.post("/users/bulk-import", response_model=list[UserPublic])
def bulk_import_users(
    payload: BulkUserImportRequest,
    current_user: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
) -> list[UserPublic]:
    reader = csv.DictReader(io.StringIO(payload.csv_text))
    headers = {(h or "").strip().lower() for h in (reader.fieldnames or [])}
    required = {"email", "full_name", "role"}
    if not required.issubset(headers):
        raise HTTPException(status_code=400, detail="CSV must include headers: email,full_name,role[,password]")

    created: list[User] = []
    for row in reader:
        email = (row.get("email") or "").strip().lower()
        if not email:
            continue
        if db.scalar(select(User).where(User.email == email)):
            continue
        role = (row.get("role") or "STUDENT").strip().upper()
        _get_role_or_400(db, role)
        status_value = (row.get("status") or ("ACTIVE" if role == "STUDENT" else "PENDING")).strip().upper()
        try:
            status_enum = UserStatus(status_value)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid status for {email}.")
        temp_password = (row.get("password") or "").strip() or secrets.token_urlsafe(12)
        user = User(
            email=email,
            full_name=(row.get("full_name") or email.split("@")[0]).strip(),
            password_hash=hash_password(temp_password),
            status=status_enum,
            is_email_verified=True,
        )
        db.add(user)
        db.flush()
        _assign_role(db, user, role, None, primary=True)
        roll = (row.get("roll_number") or "").strip()
        if role == "STUDENT" and roll:
            db.add(StudentProfile(user_id=user.id, roll_number=roll))
        record_audit(
            db,
            actor_id=current_user.id,
            action="USER_BULK_IMPORTED",
            target_type="user",
            target_id=str(user.id),
            old_value=None,
            new_value={"email": email, "role": role, "status": status_value},
            details="Bulk import",
        )
        created.append(user)
    db.commit()
    for u in created:
        db.refresh(u)
    return [serialize_user(db, u) for u in created]


def _issue_password_setup_link(db: Session, user: User) -> tuple[str, bool]:
    token = secrets.token_urlsafe(24)
    now = datetime.now(timezone.utc)
    db.add(
        PasswordSetupToken(
            user_id=user.id,
            token=hash_setup_token(token),
            expires_at=now + timedelta(days=2),
        )
    )
    link = f"/set-password?email={user.email}&token={token}"
    sent = send_email_notification(
        user.email,
        "Prakalp Account Created — Set Your Password",
        f"Hello {user.full_name},\n\nYour Prakalp account has been created. Set your password using this one-time link (valid for 2 days): {link}\nOne-time token: {token}",
    )
    return token, sent


@router.post("/users/{user_id}/resend-setup-link")
def resend_password_setup_link(
    user_id: uuid.UUID,
    current_user: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
) -> dict:
    target_user = db.get(User, user_id)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found.")
    token, sent = _issue_password_setup_link(db, target_user)
    record_audit(
        db,
        actor_id=current_user.id,
        action="PASSWORD_SETUP_LINK_RESENT",
        target_type="user",
        target_id=str(target_user.id),
    )
    db.commit()
    return {"sent": True, "email_dispatched": sent, "dev_token": None if sent else token}


@router.patch("/users/{user_id}", response_model=UserPublic)
def update_user(
    user_id: uuid.UUID,
    payload: AdminUpdateUserRequest,
    current_user: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
) -> UserPublic:
    target_user = db.get(User, user_id)
    if not target_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    old = {
        "status": target_user.status.value,
        "department_id": str(target_user.department_id) if target_user.department_id else None,
        "roles": get_role_names(db, target_user),
    }
    if target_user.id == current_user.id and payload.status and payload.status != target_user.status.value:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Administrators cannot change their own active status.")

    if payload.status is not None:
        try:
            target_user.status = UserStatus(payload.status)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid status.")
        if target_user.status in {UserStatus.REJECTED, UserStatus.SUSPENDED}:
            target_user.is_active = False
            now = datetime.now(timezone.utc)
            for assignment in db.scalars(
                select(UserRoleAssignment).where(
                    UserRoleAssignment.user_id == target_user.id,
                    UserRoleAssignment.valid_to.is_(None),
                )
            ).all():
                assignment.valid_to = now
                assignment.is_primary = False
    if payload.department_id is not None:
        target_user.department_id = payload.department_id
    if payload.role is not None:
        _assign_role(db, target_user, payload.role, payload.department_id or target_user.department_id, primary=bool(payload.is_primary))

    record_audit(
        db,
        actor_id=current_user.id,
        action="USER_UPDATED_BY_ADMIN",
        target_type="user",
        target_id=str(target_user.id),
        old_value=old,
        new_value={
            "status": target_user.status.value,
            "department_id": str(target_user.department_id) if target_user.department_id else None,
            "roles": get_role_names(db, target_user),
        },
        details="User updated",
    )
    db.commit()
    db.refresh(target_user)
    return serialize_user(db, target_user)


@router.get("/departments", response_model=list[DepartmentPublic])
def list_departments(
    q: str | None = None,
    limit: int = 100,
    offset: int = 0,
    current_user: User = Depends(require_permission("departments.read")),
    db: Session = Depends(get_db),
) -> list[DepartmentPublic]:
    stmt = select(Department).order_by(Department.name.asc())
    items = list(db.scalars(stmt).all())
    if q:
        ql=q.lower(); items=[d for d in items if ql in d.name.lower() or ql in d.code.lower()]
    limit=min(max(limit,1),200); offset=max(offset,0)
    return [DepartmentPublic.model_validate(i) for i in items[offset:offset+limit]]


@router.post("/departments", response_model=DepartmentPublic, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreateRequest,
    current_user: User = Depends(require_permission("departments.manage")),
    db: Session = Depends(get_db),
) -> DepartmentPublic:
    existing = db.scalar(select(Department).where((Department.name == payload.name.strip()) | (Department.code == payload.code.strip().upper())))
    if existing:
        raise HTTPException(status_code=409, detail="Department already exists.")
    dept = Department(name=payload.name.strip(), code=payload.code.strip().upper())
    db.add(dept)
    db.flush()
    record_audit(db, actor_id=current_user.id, action="DEPARTMENT_CREATED", target_type="department", target_id=str(dept.id), old_value=None, new_value={"name": dept.name, "code": dept.code})
    db.commit()
    db.refresh(dept)
    return DepartmentPublic.model_validate(dept)


@router.patch("/departments/{dept_id}/group-size", response_model=DepartmentPublic)
def update_department_group_size(
    dept_id: uuid.UUID,
    payload: DepartmentGroupSizeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DepartmentPublic:
    if not (user_has_role(db, current_user, "HOD") or user_has_role(db, current_user, "ADMIN")):
        raise HTTPException(status_code=403, detail="Only HOD or Admin can update department group size limits.")
    if user_has_role(db, current_user, "HOD") and not user_has_role(db, current_user, "ADMIN"):
        assert_department_scope(db, current_user, dept_id)
    if payload.min_group_size > payload.max_group_size:
        raise HTTPException(status_code=400, detail="min_group_size cannot exceed max_group_size.")
    dept = db.get(Department, dept_id)
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found.")
    old = {"min_group_size": dept.min_group_size, "max_group_size": dept.max_group_size}
    dept.min_group_size = payload.min_group_size
    dept.max_group_size = payload.max_group_size
    record_audit(
        db,
        actor_id=current_user.id,
        action="DEPARTMENT_GROUP_SIZE_UPDATED",
        target_type="department",
        target_id=str(dept.id),
        old_value=old,
        new_value={"min_group_size": dept.min_group_size, "max_group_size": dept.max_group_size},
    )
    db.commit()
    db.refresh(dept)
    return DepartmentPublic.model_validate(dept)


@router.get("/divisions", response_model=list[DivisionPublic])
def list_divisions(
    batch_id: uuid.UUID | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DivisionPublic]:
    stmt = select(Division).order_by(Division.name.asc())
    if batch_id:
        stmt = stmt.where(Division.batch_id == batch_id)
    rows = list(db.scalars(stmt).all())
    scoped = get_scoped_department_ids(db, current_user)
    if scoped is not None:
        batch_ids = {b.id for b in db.scalars(select(Batch).where(Batch.department_id.in_(scoped))).all()}
        rows = [r for r in rows if r.batch_id in batch_ids]
    return [DivisionPublic.model_validate(r) for r in rows]


@router.post("/divisions", response_model=DivisionPublic, status_code=status.HTTP_201_CREATED)
def create_division(
    payload: DivisionCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DivisionPublic:
    if not (
        user_has_role(db, current_user, "ADMIN")
        or user_has_role(db, current_user, "HOD")
        or user_has_role(db, current_user, "COORDINATOR")
    ):
        raise HTTPException(status_code=403, detail="Insufficient permissions to create divisions.")
    batch = db.get(Batch, payload.batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found.")
    assert_department_scope(db, current_user, batch.department_id)
    name = payload.name.strip().upper()
    existing = db.scalar(select(Division).where(Division.batch_id == batch.id, Division.name == name))
    if existing:
        raise HTTPException(status_code=409, detail=f"Division {name} already exists in this batch.")
    div = Division(batch_id=batch.id, name=name)
    db.add(div)
    db.flush()
    record_audit(
        db,
        actor_id=current_user.id,
        action="DIVISION_CREATED",
        target_type="division",
        target_id=str(div.id),
        new_value={"batch_id": str(batch.id), "name": name},
    )
    db.commit()
    db.refresh(div)
    return DivisionPublic.model_validate(div)


@router.get("/academic-years", response_model=list[AcademicYearPublic])
def list_academic_years(
    q: str | None = None,
    limit: int = 100,
    offset: int = 0,
    current_user: User = Depends(require_permission("academic_years.read")),
    db: Session = Depends(get_db),
) -> list[AcademicYearPublic]:
    items = list(db.scalars(select(AcademicYear).order_by(AcademicYear.name.desc())).all())
    if q:
        ql=q.lower(); items=[i for i in items if ql in i.name.lower()]
    limit=min(max(limit,1),200); offset=max(offset,0)
    return [AcademicYearPublic.model_validate(i) for i in items[offset:offset+limit]]


@router.post("/academic-years", response_model=AcademicYearPublic, status_code=status.HTTP_201_CREATED)
def create_academic_year(
    payload: AcademicYearCreateRequest,
    current_user: User = Depends(require_permission("academic_years.manage")),
    db: Session = Depends(get_db),
) -> AcademicYearPublic:
    existing = db.scalar(select(AcademicYear).where(AcademicYear.name == payload.name.strip()))
    if existing:
        raise HTTPException(status_code=409, detail="Academic year already exists.")
    ay = AcademicYear(name=payload.name.strip(), is_active=payload.is_active)
    db.add(ay)
    db.flush()
    record_audit(db, actor_id=current_user.id, action="ACADEMIC_YEAR_CREATED", target_type="academic_year", target_id=str(ay.id), old_value=None, new_value={"name": ay.name, "is_active": ay.is_active})
    db.commit()
    db.refresh(ay)
    return AcademicYearPublic.model_validate(ay)


@router.get("/batches", response_model=list[BatchPublic])
def list_batches(
    department_id: uuid.UUID | None = None,
    academic_year_id: uuid.UUID | None = None,
    q: str | None = None,
    limit: int = 100,
    offset: int = 0,
    current_user: User = Depends(require_permission("batches.read")),
    db: Session = Depends(get_db),
) -> list[BatchPublic]:
    scoped_ids = get_scoped_department_ids(db, current_user)
    if department_id is not None and scoped_ids is not None:
        assert_department_scope(db, current_user, department_id)

    stmt = select(Batch).order_by(Batch.created_at.desc())
    if scoped_ids is not None:
        stmt = stmt.where(Batch.department_id.in_(scoped_ids))
    if department_id:
        stmt = stmt.where(Batch.department_id == department_id)
    if academic_year_id:
        stmt = stmt.where(Batch.academic_year_id == academic_year_id)
    items = list(db.scalars(stmt).all())
    if q:
        ql=q.lower(); items=[i for i in items if ql in i.name.lower()]
    limit=min(max(limit,1),200); offset=max(offset,0)
    return [BatchPublic.model_validate(i) for i in items[offset:offset+limit]]


@router.post("/batches", response_model=BatchPublic, status_code=status.HTTP_201_CREATED)
def create_batch(
    payload: BatchCreateRequest,
    current_user: User = Depends(require_permission("batches.manage")),
    db: Session = Depends(get_db),
) -> BatchPublic:
    if not db.get(Department, payload.department_id):
        raise HTTPException(status_code=400, detail="Department not found.")
    if not db.get(AcademicYear, payload.academic_year_id):
        raise HTTPException(status_code=400, detail="Academic year not found.")
    existing = db.scalar(
        select(Batch).where(
            Batch.department_id == payload.department_id,
            Batch.academic_year_id == payload.academic_year_id,
            Batch.name == payload.name.strip(),
        )
    )
    if existing:
        raise HTTPException(status_code=409, detail="Batch already exists.")
    batch = Batch(
        department_id=payload.department_id,
        academic_year_id=payload.academic_year_id,
        name=payload.name.strip(),
        semester=payload.semester.strip() if payload.semester else None,
    )
    db.add(batch)
    db.flush()
    record_audit(db, actor_id=current_user.id, action="BATCH_CREATED", target_type="batch", target_id=str(batch.id), old_value=None, new_value={"name": batch.name, "department_id": str(batch.department_id)})
    db.commit()
    db.refresh(batch)
    return BatchPublic.model_validate(batch)


@router.get("/audit-logs", response_model=list[AuditLogPublic])
def list_audit_logs(
    limit: int = 50,
    current_user: User = Depends(require_permission("audit.read")),
    db: Session = Depends(get_db),
) -> list[AuditLogPublic]:
    capped_limit = min(max(limit, 1), 200)
    logs = db.scalars(
        select(AuditLog)
        .where(AuditLog.archived.is_(False))
        .order_by(AuditLog.created_at.desc())
        .limit(capped_limit)
    ).all()
    return [AuditLogPublic.model_validate(item) for item in logs]


class ProposalSettingsOut(BaseModel):
    min_proposals: int = 3
    max_proposals: int = 3
    max_pdf_size_kb: int = 200
    edit_window_hours: int = 48
    college_name: str = "Prakalp Institute of Technology"
    email_enabled: bool = False


class ProposalSettingsPublic(BaseModel):
    min_proposals: int = 3
    max_proposals: int = 3
    max_pdf_size_kb: int = 200
    edit_window_hours: int = 48


class ProposalSettingsUpdate(BaseModel):
    min_proposals: int | None = Field(default=None, ge=1, le=3)
    max_proposals: int | None = Field(default=None, ge=1, le=3)
    max_pdf_size_kb: int | None = Field(default=None, ge=150, le=200)
    edit_window_hours: int | None = Field(default=None, ge=1, le=720)
    college_name: str | None = Field(default=None, min_length=2, max_length=160)
    email_enabled: bool | None = None


@router.get("/settings", response_model=ProposalSettingsOut)
def get_system_settings(
    current_user: User = Depends(require_permission("settings.read")),
    db: Session = Depends(get_db),
) -> ProposalSettingsOut:
    row = db.scalar(select(SystemSetting).where(SystemSetting.key == "proposal_config"))
    val = row.value if row and isinstance(row.value, dict) else {}
    return ProposalSettingsOut(**val)


@router.get("/settings/public", response_model=ProposalSettingsPublic)
def get_public_settings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProposalSettingsPublic:
    row = db.scalar(select(SystemSetting).where(SystemSetting.key == "proposal_config"))
    val = row.value if row and isinstance(row.value, dict) else {}
    return ProposalSettingsPublic(
        min_proposals=int(val.get("min_proposals", 3)),
        max_proposals=int(val.get("max_proposals", 3)),
        max_pdf_size_kb=int(val.get("max_pdf_size_kb", 200)),
        edit_window_hours=int(val.get("edit_window_hours", 48)),
    )


@router.patch("/settings", response_model=ProposalSettingsOut)
def update_system_settings(
    payload: ProposalSettingsUpdate,
    current_user: User = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_db),
) -> ProposalSettingsOut:
    row = db.scalar(select(SystemSetting).where(SystemSetting.key == "proposal_config"))
    val = dict(row.value) if row and isinstance(row.value, dict) else ProposalSettingsOut().model_dump()
    if payload.min_proposals is not None:
        val["min_proposals"] = payload.min_proposals
    if payload.max_proposals is not None:
        val["max_proposals"] = payload.max_proposals
    if val["min_proposals"] > val["max_proposals"]:
        raise HTTPException(status_code=400, detail="min_proposals cannot exceed max_proposals.")
    if payload.max_pdf_size_kb is not None:
        if payload.max_pdf_size_kb not in {150, 200}:
            raise HTTPException(status_code=400, detail="max_pdf_size_kb must be 150 or 200.")
        val["max_pdf_size_kb"] = payload.max_pdf_size_kb
    if payload.edit_window_hours is not None:
        val["edit_window_hours"] = payload.edit_window_hours
    if payload.college_name is not None:
        val["college_name"] = payload.college_name.strip()
    if payload.email_enabled is not None:
        val["email_enabled"] = payload.email_enabled

    if not row:
        row = SystemSetting(key="proposal_config", value=val, updated_by=current_user.id)
        db.add(row)
    else:
        row.value = val
        row.updated_by = current_user.id
    record_audit(db, actor_id=current_user.id, action="SETTINGS_UPDATED", target_type="system_setting", target_id="proposal_config", new_value=val)
    db.commit()
    return ProposalSettingsOut(**val)


# ---------------------------------------------------------------------------
# Faculty max_groups & Marks Visibility (HOD Request -> Admin Control)
# ---------------------------------------------------------------------------


@router.patch("/faculty/{user_id}/profile", response_model=FacultyProfileOut)
def update_faculty_profile(
    user_id: uuid.UUID,
    payload: FacultyProfileUpdateRequest,
    current_user: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
) -> FacultyProfileOut:
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    fp = db.scalar(select(FacultyProfile).where(FacultyProfile.user_id == user_id))
    if not fp:
        fp = FacultyProfile(user_id=user_id, max_groups=payload.max_groups)
        db.add(fp)
    if payload.faculty_code is not None:
        fp.faculty_code = payload.faculty_code.strip() or None
    if payload.designation is not None:
        fp.designation = payload.designation.strip() or None
    if payload.employment_status is not None:
        fp.employment_status = payload.employment_status.strip().upper()
    fp.max_groups = payload.max_groups
    record_audit(
        db,
        actor_id=current_user.id,
        action="FACULTY_PROFILE_UPDATED",
        target_type="user",
        target_id=str(user_id),
        new_value={"max_groups": fp.max_groups, "designation": fp.designation},
    )
    db.commit()
    db.refresh(fp)
    return FacultyProfileOut.model_validate(fp)


@router.get("/marks-visibility", response_model=list[MarksVisibilityOut])
def list_marks_visibility(
    current_user: User = Depends(require_permission("marks.read")),
    db: Session = Depends(get_db),
) -> list[MarksVisibilityOut]:
    depts = {d.id: d.name for d in db.scalars(select(Department)).all()}
    rows = list(db.scalars(select(MarksVisibility).order_by(MarksVisibility.updated_at.desc())).all())
    return [
        MarksVisibilityOut(
            id=r.id,
            department_id=r.department_id,
            department_name=depts.get(r.department_id) if r.department_id else "All Departments",
            academic_year_id=r.academic_year_id,
            is_visible=r.is_visible,
            hod_requested_by=r.hod_requested_by,
            hod_requested_at=r.hod_requested_at,
            hod_request_note=r.hod_request_note,
            updated_at=r.updated_at,
        )
        for r in rows
    ]


@router.post("/marks-visibility/request", response_model=MarksVisibilityOut, status_code=status.HTTP_201_CREATED)
def request_marks_visibility(
    payload: MarksVisibilityRequest,
    current_user: User = Depends(require_permission("marks.read")),
    db: Session = Depends(get_db),
) -> MarksVisibilityOut:
    if not user_has_role(db, current_user, "HOD") and not user_has_role(db, current_user, "ADMIN"):
        raise HTTPException(status_code=403, detail="Only HOD can request marks publication.")
    dept_id = payload.department_id or current_user.department_id
    row = db.scalar(
        select(MarksVisibility).where(
            MarksVisibility.department_id == dept_id,
            MarksVisibility.academic_year_id == payload.academic_year_id,
        )
    )
    now = datetime.now(timezone.utc)
    if not row:
        row = MarksVisibility(
            department_id=dept_id,
            academic_year_id=payload.academic_year_id,
            is_visible=False,
        )
        db.add(row)
    row.hod_requested_by = current_user.id
    row.hod_requested_at = now
    row.hod_request_note = payload.note.strip()
    row.updated_by = current_user.id
    record_audit(
        db,
        actor_id=current_user.id,
        action="MARKS_VISIBILITY_REQUESTED",
        target_type="marks_visibility",
        target_id=str(dept_id or "global"),
        new_value={"note": row.hod_request_note},
    )
    db.commit()
    db.refresh(row)
    dept = db.get(Department, dept_id) if dept_id else None
    return MarksVisibilityOut(
        id=row.id,
        department_id=row.department_id,
        department_name=dept.name if dept else "All Departments",
        academic_year_id=row.academic_year_id,
        is_visible=row.is_visible,
        hod_requested_by=row.hod_requested_by,
        hod_requested_at=row.hod_requested_at,
        hod_request_note=row.hod_request_note,
        updated_at=row.updated_at,
    )


@router.patch("/marks-visibility/{visibility_id}", response_model=MarksVisibilityOut)
def toggle_marks_visibility(
    visibility_id: uuid.UUID,
    payload: MarksVisibilityUpdate,
    current_user: User = Depends(require_permission("marks.publish")),
    db: Session = Depends(get_db),
) -> MarksVisibilityOut:
    if not user_has_role(db, current_user, "ADMIN"):
        raise HTTPException(status_code=403, detail="Only Admin can publish or hide student marks visibility.")
    row = db.get(MarksVisibility, visibility_id)
    if not row:
        raise HTTPException(status_code=404, detail="Marks visibility record not found.")
    old = {"is_visible": row.is_visible}
    row.is_visible = payload.is_visible
    row.updated_by = current_user.id
    record_audit(
        db,
        actor_id=current_user.id,
        action="MARKS_VISIBILITY_UPDATED",
        target_type="marks_visibility",
        target_id=str(row.id),
        old_value=old,
        new_value={"is_visible": row.is_visible},
    )
    db.commit()
    db.refresh(row)
    dept = db.get(Department, row.department_id) if row.department_id else None
    return MarksVisibilityOut(
        id=row.id,
        department_id=row.department_id,
        department_name=dept.name if dept else "All Departments",
        academic_year_id=row.academic_year_id,
        is_visible=row.is_visible,
        hod_requested_by=row.hod_requested_by,
        hod_requested_at=row.hod_requested_at,
        hod_request_note=row.hod_request_note,
        updated_at=row.updated_at,
    )


# ---------------------------------------------------------------------------
# ERP Import Workflow: Upload -> Preview -> Duplicate Resolution -> Confirm
# ---------------------------------------------------------------------------

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalize_row(raw: dict[str, str], mapping: dict[str, str]) -> dict[str, str]:
    out: dict[str, str] = {}
    lower_raw = {str(k).strip().lower(): (str(v).strip() if v is not None else "") for k, v in raw.items()}
    for target_field, source_col in mapping.items():
        if source_col and source_col.strip().lower() in lower_raw:
            out[target_field] = lower_raw[source_col.strip().lower()]
    # Fallback direct field names if not in mapping
    for k, v in lower_raw.items():
        norm_k = k.replace(" ", "_").replace("-", "_")
        if norm_k not in out and v:
            out[norm_k] = v
    return out


@router.post("/imports/preview", response_model=UploadBatchDetailOut, status_code=status.HTTP_201_CREATED)
async def preview_erp_import(
    import_type: str = Form(..., pattern="^(STUDENT|FACULTY)$"),
    academic_year_id: uuid.UUID | None = Form(default=None),
    column_mapping_json: str | None = Form(default=None),
    file: UploadFile = File(...),
    current_user: User = Depends(require_permission("erp.import")),
    db: Session = Depends(get_db),
) -> UploadBatchDetailOut:
    fname = file.filename or "erp_import.csv"
    lower_name = fname.lower()
    if not (lower_name.endswith(".csv") or lower_name.endswith(".xlsx") or lower_name.endswith(".xlsm")):
        raise HTTPException(status_code=400, detail="Please upload a valid .csv or .xlsx ERP export file.")
    raw_bytes = await file.read()
    if len(raw_bytes) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Import file exceeds 5 MB limit.")

    mapping: dict[str, str] = {}
    if column_mapping_json:
        try:
            mapping = json.loads(column_mapping_json)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid column_mapping_json.")

    rows: list[dict[str, str]] = []
    if lower_name.endswith(".csv"):
        try:
            text_content = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            text_content = raw_bytes.decode("latin-1")
        reader = csv.DictReader(io.StringIO(text_content))
        rows = list(reader)
    else:
        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
        ws = wb.active
        iter_rows = ws.iter_rows(values_only=True)
        try:
            headers = [str(h or "").strip() for h in next(iter_rows)]
        except StopIteration:
            headers = []
        for vals in iter_rows:
            if not any(v is not None and str(v).strip() != "" for v in vals):
                continue
            rows.append(
                {
                    headers[i]: ("" if i >= len(vals) or vals[i] is None else str(vals[i]).strip())
                    for i in range(len(headers))
                    if headers[i]
                }
            )

    if not rows:
        raise HTTPException(status_code=400, detail="ERP file contains no data rows.")

    depts = list(db.scalars(select(Department)).all())
    dept_by_code = {d.code.strip().lower(): d for d in depts}
    dept_by_name = {d.name.strip().lower(): d for d in depts}

    existing_users = list(db.scalars(select(User)).all())
    user_by_email = {u.email.lower(): u for u in existing_users}
    users_by_name: dict[str, list[User]] = {}
    for u in existing_users:
        users_by_name.setdefault(u.full_name.strip().lower(), []).append(u)

    profiles_by_roll = {
        (sp.roll_number.strip().lower(), sp.department_id): sp
        for sp in db.scalars(select(StudentProfile)).all()
        if sp.roll_number
    }

    batch = UploadBatch(
        uploaded_by=current_user.id,
        import_type=import_type,
        file_name=fname,
        academic_year_id=academic_year_id,
        status="PREVIEW",
        total_rows=len(rows),
        column_mapping=mapping,
    )
    db.add(batch)
    db.flush()

    preview_rows: list[dict] = []
    errors_out: list[UploadError] = []
    dups_out: list[DuplicateCandidate] = []
    valid_count = 0
    invalid_count = 0
    dup_count = 0

    for idx, raw_row in enumerate(rows, start=2):
        row = _normalize_row(raw_row, mapping)
        email = (row.get("email") or row.get("personal_email") or row.get("official_email") or "").lower()
        full_name = row.get("full_name") or row.get("name") or ""
        dept_key = (row.get("department") or row.get("department_code") or "").lower()
        dept = dept_by_code.get(dept_key) or dept_by_name.get(dept_key)
        roll_no = row.get("roll_number") or row.get("roll_no") or ""
        erp_id = row.get("erp_id") or row.get("student_erp_id") or row.get("faculty_id") or ""

        row_errors: list[tuple[str, str]] = []
        if not full_name:
            row_errors.append(("full_name", "Full Name is required."))
        if not email or not _EMAIL_RE.match(email):
            row_errors.append(("email", "Valid email address is required."))
        if dept_key and not dept:
            row_errors.append(("department", f"Unknown department '{row.get('department') or row.get('department_code')}'."))
        if import_type == "STUDENT" and not roll_no:
            row_errors.append(("roll_number", "Roll Number is required for Student import."))

        if row_errors:
            invalid_count += 1
            for field_name, msg in row_errors:
                err = UploadError(batch_id=batch.id, row_number=idx, field_name=field_name, error_message=msg, raw_row=raw_row)
                db.add(err)
                errors_out.append(err)
            preview_rows.append({"row_number": idx, "status": "INVALID", "full_name": full_name, "email": email, "errors": [m for _, m in row_errors]})
            continue

        # Non-name-only duplicate detection
        match_reasons: list[str] = []
        matched_user: User | None = None
        if email in user_by_email:
            matched_user = user_by_email[email]
            match_reasons.append("Exact email match")
        elif import_type == "STUDENT" and dept and (roll_no.lower(), dept.id) in profiles_by_roll:
            sp = profiles_by_roll[(roll_no.lower(), dept.id)]
            matched_user = db.get(User, sp.user_id)
            match_reasons.append("Same Roll Number in department")
        elif full_name.strip().lower() in users_by_name:
            incoming_phone = (row.get("phone") or row.get("mobile") or "").strip()
            for candidate_u in users_by_name[full_name.strip().lower()]:
                same_dept = dept is not None and candidate_u.department_id == dept.id
                same_phone = bool(incoming_phone and candidate_u.phone and incoming_phone == candidate_u.phone.strip())
                if same_dept and same_phone:
                    matched_user = candidate_u
                    match_reasons.append("Strict non-ID profile match (name, department, and phone match even with different ID/email)")
                    break
            if not matched_user:
                matched_user = users_by_name[full_name.strip().lower()][0]
                match_reasons.append("Name matches existing user with different email/roll (requires manual review)")

        if matched_user:
            dup_count += 1
            cand = DuplicateCandidate(
                batch_id=batch.id,
                row_number=idx,
                existing_user_id=matched_user.id,
                incoming_data={**row, "department_id": str(dept.id) if dept else None, "roll_number": roll_no, "erp_id": erp_id},
                match_reasons=match_reasons,
                resolution_status="PENDING",
            )
            db.add(cand)
            dups_out.append(cand)
            preview_rows.append({"row_number": idx, "status": "DUPLICATE", "full_name": full_name, "email": email, "reasons": match_reasons})
        else:
            valid_count += 1
            preview_rows.append({
                "row_number": idx,
                "status": "NEW",
                "full_name": full_name,
                "email": email,
                "department_id": str(dept.id) if dept else None,
                "department": dept.code if dept else None,
                "roll_number": roll_no,
                "erp_id": erp_id,
                "class_name": row.get("class_name") or row.get("class") or None,
                "semester": row.get("semester") or None,
                "section": row.get("section") or None,
                "phone": row.get("phone") or row.get("mobile") or None,
                "admission_status": row.get("admission_status") or "REGULAR",
                "designation": row.get("designation") or None,
                "max_groups": int(row.get("max_groups") or 4) if str(row.get("max_groups") or "").isdigit() else 4,
            })

    batch.valid_rows = valid_count
    batch.invalid_rows = invalid_count
    batch.duplicate_rows = dup_count
    batch.preview_rows = preview_rows
    db.commit()
    db.refresh(batch)

    return _serialize_batch_detail(db, batch)


def _serialize_batch_detail(db: Session, batch: UploadBatch) -> UploadBatchDetailOut:
    errs = list(db.scalars(select(UploadError).where(UploadError.batch_id == batch.id).order_by(UploadError.row_number.asc())).all())
    dups = list(db.scalars(select(DuplicateCandidate).where(DuplicateCandidate.batch_id == batch.id).order_by(DuplicateCandidate.row_number.asc())).all())
    dup_outs: list[DuplicateCandidateOut] = []
    for d in dups:
        ex_user = db.get(User, d.existing_user_id) if d.existing_user_id else None
        ex_sp = db.scalar(select(StudentProfile).where(StudentProfile.user_id == ex_user.id)) if ex_user else None
        dup_outs.append(
            DuplicateCandidateOut(
                id=d.id,
                row_number=d.row_number,
                existing_user_id=d.existing_user_id,
                existing_name=ex_user.full_name if ex_user else None,
                existing_email=ex_user.email if ex_user else None,
                existing_roll_number=ex_sp.roll_number if ex_sp else None,
                incoming_data=d.incoming_data,
                match_reasons=list(d.match_reasons or []),
                resolution_status=d.resolution_status,
                resolution_note=d.resolution_note,
            )
        )
    return UploadBatchDetailOut(
        **UploadBatchOut.model_validate(batch).model_dump(),
        preview_rows=list(batch.preview_rows or []),
        errors=[UploadErrorOut.model_validate(e) for e in errs],
        duplicates=dup_outs,
    )


@router.get("/imports/batches", response_model=list[UploadBatchOut])
def list_import_batches(
    current_user: User = Depends(require_permission("erp.import")),
    db: Session = Depends(get_db),
) -> list[UploadBatchOut]:
    rows = list(db.scalars(select(UploadBatch).order_by(UploadBatch.created_at.desc()).limit(50)).all())
    return [UploadBatchOut.model_validate(b) for b in rows]


@router.get("/imports/batches/{batch_id}", response_model=UploadBatchDetailOut)
def get_import_batch_detail(
    batch_id: uuid.UUID,
    current_user: User = Depends(require_permission("erp.import")),
    db: Session = Depends(get_db),
) -> UploadBatchDetailOut:
    batch = db.get(UploadBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found.")
    return _serialize_batch_detail(db, batch)


@router.get("/imports/batches/{batch_id}/errors-csv")
def download_import_errors_csv(
    batch_id: uuid.UUID,
    current_user: User = Depends(require_permission("erp.import")),
    db: Session = Depends(get_db),
) -> Response:
    batch = db.get(UploadBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found.")
    errs = list(db.scalars(select(UploadError).where(UploadError.batch_id == batch.id).order_by(UploadError.row_number.asc())).all())
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["row_number", "field_name", "error_message", "raw_row"])
    for e in errs:
        writer.writerow([e.row_number, e.field_name or "", e.error_message, json.dumps(e.raw_row or {})])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="import_errors_{batch.id}.csv"', "X-Content-Type-Options": "nosniff"},
    )


@router.post("/imports/duplicates/{candidate_id}/resolve", response_model=DuplicateCandidateOut)
def resolve_duplicate_candidate(
    candidate_id: uuid.UUID,
    payload: DuplicateResolveRequest,
    current_user: User = Depends(require_permission("erp.import")),
    db: Session = Depends(get_db),
) -> DuplicateCandidateOut:
    cand = db.get(DuplicateCandidate, candidate_id)
    if not cand:
        raise HTTPException(status_code=404, detail="Duplicate candidate not found.")
    status_map = {"MERGE": "MERGED", "SKIP": "SKIPPED", "CREATE_NEW": "CREATED_NEW"}
    cand.resolution_status = status_map[payload.action]
    cand.resolved_by = current_user.id
    cand.resolved_at = datetime.now(timezone.utc)
    cand.resolution_note = payload.note
    record_audit(
        db,
        actor_id=current_user.id,
        action="IMPORT_DUPLICATE_RESOLVED",
        target_type="duplicate_candidate",
        target_id=str(cand.id),
        new_value={"resolution_status": cand.resolution_status, "note": payload.note},
    )
    db.commit()
    ex_user = db.get(User, cand.existing_user_id) if cand.existing_user_id else None
    ex_sp = db.scalar(select(StudentProfile).where(StudentProfile.user_id == ex_user.id)) if ex_user else None
    return DuplicateCandidateOut(
        id=cand.id,
        row_number=cand.row_number,
        existing_user_id=cand.existing_user_id,
        existing_name=ex_user.full_name if ex_user else None,
        existing_email=ex_user.email if ex_user else None,
        existing_roll_number=ex_sp.roll_number if ex_sp else None,
        incoming_data=cand.incoming_data,
        match_reasons=list(cand.match_reasons or []),
        resolution_status=cand.resolution_status,
        resolution_note=cand.resolution_note,
    )


@router.post("/imports/batches/{batch_id}/confirm", response_model=UploadBatchOut)
def confirm_erp_import(
    batch_id: uuid.UUID,
    current_user: User = Depends(require_permission("erp.import")),
    db: Session = Depends(get_db),
) -> UploadBatchOut:
    batch = db.get(UploadBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found.")
    if batch.status == "COMPLETED":
        raise HTTPException(status_code=409, detail="Import batch has already been confirmed.")

    role_name = "STUDENT" if batch.import_type == "STUDENT" else "FACULTY"
    role = _get_role_or_400(db, role_name)
    inserted = 0
    updated = 0
    failed = 0

    for item in batch.preview_rows or []:
        if item.get("status") != "NEW":
            continue
        email = str(item.get("email") or "").lower()
        if db.scalar(select(User).where(User.email == email)):
            failed += 1
            continue
        dept_id = uuid.UUID(item["department_id"]) if item.get("department_id") else None
        user = User(
            email=email,
            full_name=item["full_name"],
            password_hash=hash_password(secrets.token_urlsafe(12)),
            status=UserStatus.ACTIVE,
            department_id=dept_id,
            phone=item.get("phone"),
            is_email_verified=False,
        )
        db.add(user)
        db.flush()
        _issue_password_setup_link(db, user)
        db.add(UserRoleAssignment(user_id=user.id, role_id=role.id, department_id=dept_id, academic_year_id=batch.academic_year_id, is_primary=True))
        if batch.import_type == "STUDENT":
            db.add(
                StudentProfile(
                    user_id=user.id,
                    roll_number=item.get("roll_number") or f"ERP-{str(user.id)[:8]}",
                    department_id=dept_id,
                    class_name=item.get("class_name"),
                    semester=item.get("semester"),
                    section=item.get("section"),
                    erp_id=item.get("erp_id") or None,
                    admission_status=item.get("admission_status") or "REGULAR",
                )
            )
        else:
            db.add(
                FacultyProfile(
                    user_id=user.id,
                    faculty_code=item.get("erp_id") or None,
                    designation=item.get("designation") or "Assistant Professor",
                    max_groups=int(item.get("max_groups") or 4),
                )
            )
        inserted += 1

    # Apply explicitly approved MERGED or CREATED_NEW duplicate candidates
    dups = list(db.scalars(select(DuplicateCandidate).where(DuplicateCandidate.batch_id == batch.id)).all())
    for cand in dups:
        data = cand.incoming_data or {}
        if cand.resolution_status == "MERGED" and cand.existing_user_id:
            ex = db.get(User, cand.existing_user_id)
            if ex:
                ex.full_name = data.get("full_name") or ex.full_name
                if data.get("phone"):
                    ex.phone = data["phone"]
                updated += 1
        elif cand.resolution_status == "CREATED_NEW":
            email = str(data.get("email") or "").lower()
            if email and not db.scalar(select(User).where(User.email == email)):
                dept_id = uuid.UUID(data["department_id"]) if data.get("department_id") else None
                u = User(
                    email=email,
                    full_name=data.get("full_name") or "Imported User",
                    password_hash=hash_password(secrets.token_urlsafe(12)),
                    status=UserStatus.ACTIVE,
                    department_id=dept_id,
                )
                db.add(u)
                db.flush()
                db.add(UserRoleAssignment(user_id=u.id, role_id=role.id, department_id=dept_id, is_primary=True))
                inserted += 1

    batch.inserted_rows = inserted
    batch.updated_rows = updated
    batch.failed_rows = failed
    batch.status = "COMPLETED"
    batch.completed_at = datetime.now(timezone.utc)
    record_audit(
        db,
        actor_id=current_user.id,
        action="ERP_IMPORT_CONFIRMED",
        target_type="upload_batch",
        target_id=str(batch.id),
        new_value={"inserted": inserted, "updated": updated, "failed": failed},
    )
    db.commit()
    db.refresh(batch)
    return UploadBatchOut.model_validate(batch)


_RETENTION_DEFAULTS = {
    "retention_marks_years": 0,
    "retention_audit_years": 10,
    "retention_approved_pdf_years": 5,
    "retention_unselected_pdf_years": 2,
}


def _load_retention_settings(db: Session) -> RetentionSettingsOut:
    values = dict(_RETENTION_DEFAULTS)
    for key in _RETENTION_DEFAULTS:
        row = db.scalar(select(SystemSetting).where(SystemSetting.key == key))
        if row and row.value is not None:
            try:
                values[key] = int(row.value.get("years", values[key]))
            except (TypeError, ValueError):
                pass
    return RetentionSettingsOut(
        marks_retention_years=values["retention_marks_years"],
        audit_log_retention_years=values["retention_audit_years"],
        approved_pdf_retention_years=values["retention_approved_pdf_years"],
        unselected_pdf_retention_years=values["retention_unselected_pdf_years"],
    )


@router.get("/export-logs", response_model=list[ExportLogOut])
def list_export_logs(
    limit: int = 100,
    current_user: User = Depends(require_permission("audit.read")),
    db: Session = Depends(get_db),
) -> list[ExportLogOut]:
    rows = list(db.scalars(select(ExportLog).order_by(ExportLog.created_at.desc()).limit(min(max(limit, 1), 200))).all())
    return [ExportLogOut.model_validate(r) for r in rows]


@router.get("/retention/settings", response_model=RetentionSettingsOut)
def get_retention_settings(
    current_user: User = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_db),
) -> RetentionSettingsOut:
    return _load_retention_settings(db)


@router.put("/retention/settings", response_model=RetentionSettingsOut)
def update_retention_settings(
    payload: RetentionSettingsOut,
    current_user: User = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_db),
) -> RetentionSettingsOut:
    mapping = {
        "retention_marks_years": payload.marks_retention_years,
        "retention_audit_years": payload.audit_log_retention_years,
        "retention_approved_pdf_years": payload.approved_pdf_retention_years,
        "retention_unselected_pdf_years": payload.unselected_pdf_retention_years,
    }
    now = datetime.now(timezone.utc)
    for k, years in mapping.items():
        row = db.scalar(select(SystemSetting).where(SystemSetting.key == k))
        if not row:
            db.add(SystemSetting(key=k, value={"years": years}, updated_by=current_user.id, updated_at=now))
        else:
            row.value = {"years": years}
            row.updated_by = current_user.id
            row.updated_at = now
    record_audit(
        db,
        actor_id=current_user.id,
        action="RETENTION_SETTINGS_UPDATED",
        target_type="system_setting",
        target_id="retention",
        new_value=mapping,
    )
    db.commit()
    return _load_retention_settings(db)


def _find_retention_candidates(db: Session, settings: RetentionSettingsOut) -> list[RetentionCleanupCandidate]:
    now = datetime.now(timezone.utc)
    candidates: list[RetentionCleanupCandidate] = []
    if settings.audit_log_retention_years > 0:
        cutoff = now - timedelta(days=365 * settings.audit_log_retention_years)
        old_audits = list(
            db.scalars(select(AuditLog).where(AuditLog.created_at < cutoff, AuditLog.archived.is_(False))).all()
        )
        for a in old_audits:
            created = a.created_at if a.created_at.tzinfo else a.created_at.replace(tzinfo=timezone.utc)
            candidates.append(
                RetentionCleanupCandidate(
                    item_type="AUDIT_LOG",
                    item_id=str(a.id),
                    label=f"{a.action} ({a.target_type})",
                    created_at=a.created_at,
                    age_days=max(0, (now - created).days),
                )
            )
    projects = list(db.scalars(select(Project).where(Project.pdf_file_path.is_not(None))).all())
    for proj in projects:
        is_approved = proj.status.value in {"APPROVED", "LOCKED", "PUBLISHED"}
        years = settings.approved_pdf_retention_years if is_approved else settings.unselected_pdf_retention_years
        if years > 0:
            cutoff = now - timedelta(days=365 * years)
            ref_dt = proj.pdf_uploaded_at or proj.created_at
            created = ref_dt if ref_dt.tzinfo else ref_dt.replace(tzinfo=timezone.utc)
            if created < cutoff:
                candidates.append(
                    RetentionCleanupCandidate(
                        item_type="APPROVED_PDF" if is_approved else "UNSELECTED_PDF",
                        item_id=str(proj.id),
                        label=proj.pdf_file_name or proj.title,
                        created_at=ref_dt,
                        age_days=max(0, (now - created).days),
                    )
                )
    return candidates


@router.get("/retention/preview", response_model=RetentionPreviewOut)
def preview_retention_cleanup(
    current_user: User = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_db),
) -> RetentionPreviewOut:
    settings = _load_retention_settings(db)
    candidates = _find_retention_candidates(db, settings)
    return RetentionPreviewOut(settings=settings, total_candidates=len(candidates), candidates=candidates)


def _retention_confirmation_token(candidates: list[RetentionCleanupCandidate]) -> str:
    """Bind the confirmation token to the exact candidate set shown in the dry run."""
    fingerprint = "|".join(
        f"{c.item_type}:{c.item_id}"
        for c in sorted(candidates, key=lambda item: (item.item_type, item.item_id))
    )
    return hmac.new(get_settings().jwt_secret.encode("utf-8"), fingerprint.encode("utf-8"), hashlib.sha256).hexdigest()


class RetentionExecuteRequest(BaseModel):
    dry_run: bool = True
    confirmation_token: str | None = None


@router.post("/retention/execute")
def execute_retention_cleanup(
    payload: RetentionExecuteRequest | None = None,
    current_user: User = Depends(require_permission("settings.manage")),
    db: Session = Depends(get_db),
) -> dict:
    dry_run = payload.dry_run if payload else True
    confirmation_token = payload.confirmation_token if payload else None
    settings = _load_retention_settings(db)
    candidates = _find_retention_candidates(db, settings)
    token = _retention_confirmation_token(candidates)
    if dry_run:
        return {
            "dry_run": True,
            "total_candidates": len(candidates),
            "archived_audits": 0,
            "deleted_audits": 0,
            "deleted_files": 0,
            "confirmation_token": token,
        }
    if not confirmation_token or not hmac.compare_digest(confirmation_token, token):
        raise HTTPException(status_code=400, detail="Invalid confirmation token. Run a dry run first.")

    now = datetime.now(timezone.utc)
    archived_audits = 0
    files_to_delete: list[Path] = []
    for c in candidates:
        uid = uuid.UUID(c.item_id)
        if c.item_type == "AUDIT_LOG":
            row = db.get(AuditLog, uid)
            if row and not row.archived:
                row.archived = True
                row.archived_at = now
                archived_audits += 1
        elif c.item_type in {"APPROVED_PDF", "UNSELECTED_PDF"}:
            proj = db.get(Project, uid)
            if proj and proj.pdf_file_path:
                files_to_delete.append(Path(proj.pdf_file_path))
                proj.pdf_file_path = None
                proj.pdf_file_name = None
                proj.pdf_uploaded_at = None
    record_audit(
        db,
        actor_id=current_user.id,
        action="RETENTION_CLEANUP_EXECUTED",
        target_type="retention",
        target_id="manual_cleanup",
        new_value={"archived_audits": archived_audits, "deleted_files": len(files_to_delete)},
    )
    db.commit()

    upload_root = UPLOAD_ROOT.resolve()
    deleted_files = 0
    for file_path in files_to_delete:
        resolved = file_path.resolve()
        if resolved.is_relative_to(upload_root) and resolved.is_file():
            resolved.unlink()
            deleted_files += 1

    return {
        "dry_run": False,
        "total_candidates": len(candidates),
        "archived_audits": archived_audits,
        "deleted_audits": 0,
        "deleted_files": deleted_files,
        "confirmation_token": None,
    }
