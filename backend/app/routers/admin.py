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
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.orm.attributes import flag_modified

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
    require_roles,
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
    BulkDeleteUsersRequest,
    BulkErrorActionRequest,
    BulkUserImportRequest,
    DepartmentCreateRequest,
    DepartmentGroupSizeRequest,
    DepartmentPublic,
    DirectoryUserCreateRequest,
    DirectoryUserOut,
    DirectoryUserUpdateRequest,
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
    UploadErrorFixRequest,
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
    else:
        existing.valid_to = None
        if existing.valid_from is None:
            existing.valid_from = now
        if primary:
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


def _assert_single_active_principal(db: Session, *, exclude_user_id: uuid.UUID | None = None) -> None:
    principal_role = db.scalar(select(Role).where(Role.name == "PRINCIPAL"))
    if not principal_role:
        return
    stmt = (
        select(User)
        .join(UserRoleAssignment, UserRoleAssignment.user_id == User.id)
        .where(
            UserRoleAssignment.role_id == principal_role.id,
            UserRoleAssignment.valid_to.is_(None),
            User.status == UserStatus.ACTIVE,
            User.is_active.is_(True),
        )
    )
    if exclude_user_id is not None:
        stmt = stmt.where(User.id != exclude_user_id)
    existing = db.scalar(stmt)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Only one active Principal is allowed at a time (currently {existing.full_name} · {existing.email}). Change or disable the current Principal first.",
        )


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
    if payload.role == "PRINCIPAL" and status_enum == UserStatus.ACTIVE:
        _assert_single_active_principal(db)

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
        if target_user.status == UserStatus.ACTIVE:
            if user_has_role(db, target_user, "PRINCIPAL") or payload.role == "PRINCIPAL":
                _assert_single_active_principal(db, exclude_user_id=target_user.id)
            target_user.is_active = True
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
        _sync_user_department_roles(db, target_user, payload.department_id)
    if payload.role is not None:
        if payload.role not in {"PRINCIPAL", "HOD"}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Admin can only assign PRINCIPAL or HOD roles. HOD assigns Coordinators.",
            )
        if payload.role == "PRINCIPAL" and target_user.status == UserStatus.ACTIVE and target_user.is_active:
            _assert_single_active_principal(db, exclude_user_id=target_user.id)
        was_mentor = user_has_role(db, target_user, "MENTOR") or bool(target_user.faculty_profile)
        dept_for_role = payload.department_id or target_user.department_id
        _assign_role(db, target_user, payload.role, dept_for_role, primary=bool(payload.is_primary))
        db.flush()
        if payload.role == "HOD" and was_mentor:
            _ensure_faculty_role(db, target_user, dept_for_role)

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
    is_admin = user_has_role(db, current_user, "ADMIN")
    is_coordinator = user_has_role(db, current_user, "COORDINATOR")
    if not is_admin:
        if not is_coordinator:
            raise HTTPException(status_code=403, detail="Only Admin can modify workspace settings.")
        disallowed = [
            field
            for field in ("min_proposals", "max_proposals", "max_pdf_size_kb", "college_name", "email_enabled")
            if getattr(payload, field) is not None
        ]
        if disallowed:
            raise HTTPException(
                status_code=403,
                detail="Coordinators may only change the editing window (edit_window_hours).",
            )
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
# ERP Import Workflow: Mixed Upload -> Auto-Sort -> Fix Errors -> Duplicates -> Confirm
# ---------------------------------------------------------------------------

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_FACULTY_ROLE_TOKENS = {"faculty", "guide", "mentor", "professor", "assistant professor", "associate professor", "hod", "coordinator", "staff", "teacher", "lecturer"}
_STUDENT_ROLE_TOKENS = {"student", "learner", "ug", "pg", "scholar", "candidate"}


def _normalize_row(raw: dict[str, str], mapping: dict[str, str]) -> dict[str, str]:
    out: dict[str, str] = {}
    lower_raw = {str(k).strip().lower(): (str(v).strip() if v is not None else "") for k, v in raw.items() if k is not None}
    for target_field, source_col in mapping.items():
        if source_col and source_col.strip().lower() in lower_raw:
            out[target_field] = lower_raw[source_col.strip().lower()]
    for k, v in lower_raw.items():
        norm_k = k.replace(" ", "_").replace("-", "_")
        if norm_k not in out and v:
            out[norm_k] = v
    return out


def _normalize_semester(raw: str | None) -> str | None:
    if not raw:
        return None
    s = str(raw).strip().upper()
    if not s:
        return None
    m = re.search(r"(\d{1,2})", s)
    if m:
        num = int(m.group(1))
        if 1 <= num <= 12:
            return f"SEM-{num}"
    return s[:16]


def _normalize_section(raw: str | None) -> str | None:
    if not raw:
        return None
    s = re.sub(r"^(SECTION|SEC|DIVISION|DIV)\s*[-:]?\s*", "", str(raw).strip().upper())
    return s[:8] if s else None


def _normalize_class_name(raw: str | None) -> str | None:
    if not raw:
        return None
    s = re.sub(r"\s+", " ", str(raw).strip())
    return s[:32] if s else None


def _make_dept_code(dept_raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9\s]", "", dept_raw).strip()
    if not cleaned:
        return "GEN"
    if len(cleaned) <= 8 and " " not in cleaned:
        return cleaned.upper()
    words = [w for w in cleaned.split() if w]
    if len(words) >= 2:
        code = "".join(w[0] for w in words).upper()
        return code[:16] if len(code) >= 2 else cleaned[:10].upper()
    return cleaned[:10].upper()


def _detect_record_type(row: dict[str, str], import_type: str) -> str:
    role_raw = (
        row.get("role")
        or row.get("user_type")
        or row.get("type")
        or row.get("record_type")
        or row.get("category")
        or ""
    ).strip().lower()
    if role_raw:
        if role_raw in _FACULTY_ROLE_TOKENS or "prof" in role_raw or "fac" in role_raw or "mentor" in role_raw or "hod" in role_raw or "coord" in role_raw:
            return "MENTOR"
        if role_raw in _STUDENT_ROLE_TOKENS or "stud" in role_raw:
            return "STUDENT"
    if import_type == "STUDENT":
        return "STUDENT"
    if import_type in ("MENTOR", "FACULTY"):
        return "MENTOR"
    has_faculty_hints = bool(
        row.get("designation")
        or row.get("faculty_code")
        or row.get("faculty_id")
        or row.get("employee_id")
        or row.get("emp_id")
    )
    has_student_hints = bool(
        row.get("roll_number")
        or row.get("roll_no")
        or row.get("semester")
        or row.get("sem")
        or row.get("class_name")
        or row.get("class")
        or row.get("admission_status")
    )
    if has_faculty_hints and not has_student_hints:
        return "MENTOR"
    return "STUDENT"


def _resolve_role_label(row: dict[str, str], record_type: str) -> str:
    if record_type == "STUDENT":
        return "STUDENT"
    role_raw = (row.get("role") or row.get("designation") or "").strip().upper()
    if role_raw in {"HOD", "COORDINATOR"}:
        return role_raw
    return "MENTOR"


def _extract_row_attrs(row: dict[str, str], import_type: str) -> dict:
    record_type = _detect_record_type(row, import_type)
    role_label = _resolve_role_label(row, record_type)
    email = (
        row.get("email")
        or row.get("personal_email")
        or row.get("official_email")
        or ""
    ).strip().lower()
    full_name = (row.get("full_name") or row.get("name") or "").strip()
    dept_raw = (
        row.get("department")
        or row.get("department_code")
        or row.get("dept")
        or row.get("branch")
        or ""
    ).strip()
    roll_no = (row.get("roll_number") or row.get("roll_no") or "").strip()
    erp_id = (
        row.get("erp_id")
        or row.get("student_erp_id")
        or row.get("faculty_id")
        or row.get("faculty_code")
        or row.get("employee_id")
        or row.get("emp_id")
        or ""
    ).strip()
    class_name = _normalize_class_name(
        row.get("class_name") or row.get("class") or row.get("batch") or row.get("year")
    )
    semester = _normalize_semester(row.get("semester") or row.get("sem"))
    section = _normalize_section(
        row.get("section") or row.get("division") or row.get("div")
    )
    phone = (row.get("phone") or row.get("mobile") or "").strip() or None
    designation = (row.get("designation") or "").strip() or None
    admission_status = (row.get("admission_status") or "REGULAR").strip().upper() or "REGULAR"
    raw_max = str(row.get("max_groups") or "").strip()
    max_groups = int(raw_max) if raw_max.isdigit() and 1 <= int(raw_max) <= 50 else 4
    return {
        "record_type": record_type,
        "role": role_label,
        "email": email,
        "full_name": full_name,
        "dept_raw": dept_raw,
        "roll_number": roll_no,
        "erp_id": erp_id,
        "class_name": class_name,
        "semester": semester,
        "section": section,
        "phone": phone,
        "designation": designation,
        "admission_status": admission_status,
        "max_groups": max_groups,
    }


def _sort_preview_rows(rows: list[dict]) -> list[dict]:
    def _key(r: dict) -> tuple:
        status_rank = {"INVALID": 0, "DUPLICATE": 1, "NEW": 2, "REMOVED": 3}.get(
            str(r.get("status") or ""), 4
        )
        dept = str(r.get("department") or "ZZZ").upper()
        sem = str(r.get("semester") or "ZZZ").upper()
        cls = str(r.get("class_name") or "ZZZ").upper()
        sec = str(r.get("section") or "ZZZ").upper()
        rtype = str(r.get("record_type") or "STUDENT").upper()
        name = str(r.get("full_name") or "ZZZ").lower()
        return (dept, sem, cls, sec, rtype, status_rank, name, int(r.get("row_number") or 0))

    return sorted(rows, key=_key)


def _build_summary_breakdown(preview_rows: list[dict]) -> dict:
    active = [r for r in preview_rows if r.get("status") != "REMOVED"]
    students = sum(1 for r in active if r.get("record_type") == "STUDENT")
    faculty = sum(1 for r in active if r.get("record_type") in {"MENTOR", "FACULTY"})
    departments = sorted({str(r.get("department")) for r in active if r.get("department")})
    classes = sorted({str(r.get("class_name")) for r in active if r.get("class_name")})
    sections = sorted({str(r.get("section")) for r in active if r.get("section")})
    semesters = sorted({str(r.get("semester")) for r in active if r.get("semester")})
    auto_depts = sorted({str(r.get("department")) for r in active if r.get("auto_create_dept") and r.get("department")})
    buckets_map: dict[tuple[str, str, str, str], dict] = {}
    for r in active:
        key = (
            str(r.get("department") or "Unassigned"),
            str(r.get("class_name") or "—"),
            str(r.get("section") or "—"),
            str(r.get("semester") or "—"),
        )
        b = buckets_map.setdefault(
            key,
            {
                "department": key[0],
                "class_name": key[1],
                "section": key[2],
                "semester": key[3],
                "students": 0,
                "faculty": 0,
                "total": 0,
            },
        )
        if r.get("record_type") in {"MENTOR", "FACULTY"}:
            b["faculty"] += 1
        else:
            b["students"] += 1
        b["total"] += 1
    buckets = sorted(
        buckets_map.values(),
        key=lambda x: (x["department"], x["semester"], x["class_name"], x["section"]),
    )
    return {
        "students": students,
        "faculty": faculty,
        "departments": departments,
        "classes": classes,
        "sections": sections,
        "semesters": semesters,
        "auto_create_departments": auto_depts,
        "buckets": buckets,
    }


def _recompute_batch_counts(db: Session, batch: UploadBatch) -> None:
    rows = list(batch.preview_rows or [])
    err_row_nums = {
        e.row_number
        for e in db.scalars(select(UploadError).where(UploadError.batch_id == batch.id)).all()
    }
    dup_count = len(
        db.scalars(select(DuplicateCandidate).where(DuplicateCandidate.batch_id == batch.id)).all()
    )
    batch.valid_rows = sum(1 for r in rows if r.get("status") == "NEW")
    batch.invalid_rows = len(err_row_nums)
    batch.duplicate_rows = dup_count
    batch.total_rows = sum(1 for r in rows if r.get("status") != "REMOVED")
    batch.preview_rows = _sort_preview_rows(rows)
    flag_modified(batch, "preview_rows")


def _build_lookup_context(db: Session) -> dict:
    depts = list(db.scalars(select(Department)).all())
    existing_users = list(db.scalars(select(User)).all())
    users_by_name: dict[str, list[User]] = {}
    for u in existing_users:
        users_by_name.setdefault(u.full_name.strip().lower(), []).append(u)
    profiles_by_roll = {
        (sp.roll_number.strip().lower(), sp.department_id): sp
        for sp in db.scalars(select(StudentProfile)).all()
        if sp.roll_number
    }
    profiles_by_faculty_code = {
        fp.faculty_code.strip().lower(): fp
        for fp in db.scalars(select(FacultyProfile)).all()
        if fp.faculty_code
    }
    return {
        "dept_by_code": {d.code.strip().lower(): d for d in depts},
        "dept_by_name": {d.name.strip().lower(): d for d in depts},
        "user_by_email": {u.email.lower(): u for u in existing_users},
        "users_by_name": users_by_name,
        "profiles_by_roll": profiles_by_roll,
        "profiles_by_faculty_code": profiles_by_faculty_code,
    }


def _evaluate_row(
    db: Session,
    attrs: dict,
    ctx: dict,
) -> tuple[Department | None, str | None, bool, list[tuple[str, str]], User | None, list[str]]:
    dept_key = attrs["dept_raw"].lower()
    dept = ctx["dept_by_code"].get(dept_key) or ctx["dept_by_name"].get(dept_key) if dept_key else None
    dept_code = dept.code if dept else (_make_dept_code(attrs["dept_raw"]) if attrs["dept_raw"] else None)
    auto_create_dept = bool(attrs["dept_raw"] and not dept)

    row_errors: list[tuple[str, str]] = []
    if not attrs["full_name"]:
        row_errors.append(("full_name", "Full Name is required."))
    if not attrs["email"] or not _EMAIL_RE.match(attrs["email"]):
        row_errors.append(("email", "Valid email address is required."))
    if attrs["record_type"] == "STUDENT" and not attrs["roll_number"]:
        row_errors.append(("roll_number", "Roll Number is required for Student record."))

    if row_errors:
        return dept, dept_code, auto_create_dept, row_errors, None, []

    match_reasons: list[str] = []
    matched_user: User | None = None
    email = attrs["email"]
    roll_no = attrs["roll_number"]
    erp_id = attrs["erp_id"]
    full_name = attrs["full_name"]

    if email in ctx["user_by_email"]:
        matched_user = ctx["user_by_email"][email]
        match_reasons.append("Exact email match")
    elif attrs["record_type"] == "STUDENT" and dept and roll_no and (roll_no.lower(), dept.id) in ctx["profiles_by_roll"]:
        sp = ctx["profiles_by_roll"][(roll_no.lower(), dept.id)]
        matched_user = db.get(User, sp.user_id)
        match_reasons.append("Same Roll Number in department")
    elif attrs["record_type"] in {"MENTOR", "FACULTY"} and erp_id and erp_id.lower() in ctx["profiles_by_faculty_code"]:
        fp = ctx["profiles_by_faculty_code"][erp_id.lower()]
        matched_user = db.get(User, fp.user_id)
        match_reasons.append("Same Mentor / Employee ID")
    elif full_name.lower() in ctx["users_by_name"]:
        incoming_phone = (attrs["phone"] or "").strip()
        for candidate_u in ctx["users_by_name"][full_name.lower()]:
            same_dept = dept is not None and candidate_u.department_id == dept.id
            same_phone = bool(incoming_phone and candidate_u.phone and incoming_phone == candidate_u.phone.strip())
            if same_dept and same_phone:
                matched_user = candidate_u
                match_reasons.append("Strict non-ID profile match (name, department, and phone match)")
                break
        if not matched_user:
            matched_user = ctx["users_by_name"][full_name.lower()][0]
            match_reasons.append("Name matches existing user with different email/ID (manual review)")

    return dept, dept_code, auto_create_dept, [], matched_user, match_reasons


def _ensure_org_records(
    db: Session,
    *,
    dept_id: uuid.UUID | None,
    dept_code: str | None,
    dept_name_raw: str | None,
    class_name: str | None,
    semester: str | None,
    section: str | None,
    academic_year_id: uuid.UUID | None,
    created_counters: dict[str, int],
) -> tuple[uuid.UUID | None, uuid.UUID | None]:
    resolved_dept_id = dept_id
    if not resolved_dept_id and dept_code:
        existing_dept = db.scalar(
            select(Department).where(
                (Department.code == dept_code.upper())
                | (Department.name == (dept_name_raw or dept_code))
            )
        )
        if existing_dept:
            resolved_dept_id = existing_dept.id
        else:
            new_dept = Department(
                code=dept_code.upper()[:16],
                name=(dept_name_raw or dept_code).strip()[:120],
            )
            db.add(new_dept)
            db.flush()
            resolved_dept_id = new_dept.id
            created_counters["departments"] += 1

    resolved_batch_id: uuid.UUID | None = None
    if resolved_dept_id and class_name:
        ay_id = academic_year_id
        if not ay_id:
            active_ay = db.scalar(select(AcademicYear).where(AcademicYear.is_active.is_(True)))
            if not active_ay:
                active_ay = db.scalar(select(AcademicYear).order_by(AcademicYear.created_at.desc()))
            if not active_ay:
                yr = datetime.now(timezone.utc).year
                active_ay = AcademicYear(name=f"{yr}-{yr + 1}", is_active=True)
                db.add(active_ay)
                db.flush()
            ay_id = active_ay.id
        batch_label = f"{class_name}" if not semester else f"{class_name} ({semester})"
        batch_obj = db.scalar(
            select(Batch).where(
                Batch.department_id == resolved_dept_id,
                Batch.academic_year_id == ay_id,
                Batch.name == batch_label[:64],
            )
        )
        if not batch_obj:
            batch_obj = Batch(
                department_id=resolved_dept_id,
                academic_year_id=ay_id,
                name=batch_label[:64],
                semester=semester,
            )
            db.add(batch_obj)
            db.flush()
            created_counters["batches"] += 1
        resolved_batch_id = batch_obj.id

    if resolved_dept_id and section:
        div_obj = db.scalar(
            select(Division).where(
                Division.department_id == resolved_dept_id,
                Division.batch_id == resolved_batch_id,
                Division.name == section[:16],
            )
        )
        if not div_obj:
            db.add(
                Division(
                    department_id=resolved_dept_id,
                    batch_id=resolved_batch_id,
                    name=section[:16],
                )
            )
            db.flush()
            created_counters["divisions"] += 1

    return resolved_dept_id, resolved_batch_id


@router.post("/imports/preview", response_model=UploadBatchDetailOut, status_code=status.HTTP_201_CREATED)
async def preview_erp_import(
    import_type: str = Form("STUDENT", pattern="^(STUDENT|MENTOR|FACULTY|MIXED)$"),
    academic_year_id: uuid.UUID | None = Form(default=None),
    column_mapping_json: str | None = Form(default=None),
    target_department: str | None = Form(default=None),
    target_class_name: str | None = Form(default=None),
    target_semester: str | None = Form(default=None),
    target_section: str | None = Form(default=None),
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
        rows = [r for r in reader if any(str(v or "").strip() for v in r.values())]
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

    import_type = "MENTOR" if import_type == "FACULTY" else import_type
    ctx = _build_lookup_context(db)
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
    valid_count = 0
    invalid_count = 0
    dup_count = 0
    seen_emails_in_file: set[str] = set()

    for idx, raw_row in enumerate(rows, start=2):
        norm = _normalize_row(raw_row, mapping)
        if target_department and target_department.strip() and not (norm.get("department") or norm.get("department_code") or norm.get("dept")):
            norm["department"] = target_department.strip()
        if target_class_name and target_class_name.strip() and not (norm.get("class_name") or norm.get("class") or norm.get("batch")):
            norm["class_name"] = target_class_name.strip()
        if target_semester and target_semester.strip() and not (norm.get("semester") or norm.get("sem")):
            norm["semester"] = target_semester.strip()
        if target_section and target_section.strip() and not (norm.get("section") or norm.get("division") or norm.get("div")):
            norm["section"] = target_section.strip()
        attrs = _extract_row_attrs(norm, import_type)
        dept, dept_code, auto_create_dept, row_errors, matched_user, match_reasons = _evaluate_row(db, attrs, ctx)

        if not row_errors and attrs["email"] in seen_emails_in_file:
            row_errors.append(("email", f"Duplicate email '{attrs['email']}' appears earlier in this file."))

        clean_raw = {
            "full_name": attrs["full_name"],
            "email": attrs["email"],
            "roll_number": attrs["roll_number"],
            "erp_id": attrs["erp_id"],
            "department": attrs["dept_raw"],
            "class_name": attrs["class_name"] or "",
            "semester": attrs["semester"] or "",
            "section": attrs["section"] or "",
            "phone": attrs["phone"] or "",
            "role": attrs["role"],
            "designation": attrs["designation"] or "",
            "max_groups": attrs["max_groups"],
            "admission_status": attrs["admission_status"],
        }

        if row_errors:
            invalid_count += 1
            for field_name, msg in row_errors:
                db.add(
                    UploadError(
                        batch_id=batch.id,
                        row_number=idx,
                        field_name=field_name,
                        error_message=msg,
                        raw_row=clean_raw,
                    )
                )
            preview_rows.append({
                "row_number": idx,
                "status": "INVALID",
                "record_type": attrs["record_type"],
                "role": attrs["role"],
                "full_name": attrs["full_name"],
                "email": attrs["email"],
                "department": dept_code,
                "dept_name_raw": attrs["dept_raw"] or None,
                "auto_create_dept": auto_create_dept,
                "class_name": attrs["class_name"],
                "semester": attrs["semester"],
                "section": attrs["section"],
                "roll_number": attrs["roll_number"],
                "erp_id": attrs["erp_id"],
                "errors": [m for _, m in row_errors],
            })
            continue

        seen_emails_in_file.add(attrs["email"])

        if matched_user:
            dup_count += 1
            incoming = {
                **clean_raw,
                "record_type": attrs["record_type"],
                "department_id": str(dept.id) if dept else None,
                "department_code": dept_code,
                "auto_create_dept": auto_create_dept,
            }
            db.add(
                DuplicateCandidate(
                    batch_id=batch.id,
                    row_number=idx,
                    existing_user_id=matched_user.id,
                    incoming_data=incoming,
                    match_reasons=match_reasons,
                    resolution_status="PENDING",
                )
            )
            preview_rows.append({
                "row_number": idx,
                "status": "DUPLICATE",
                "resolution_status": "PENDING",
                "record_type": attrs["record_type"],
                "role": attrs["role"],
                "full_name": attrs["full_name"],
                "email": attrs["email"],
                "department_id": str(dept.id) if dept else None,
                "department": dept_code,
                "dept_name_raw": attrs["dept_raw"] or None,
                "auto_create_dept": auto_create_dept,
                "class_name": attrs["class_name"],
                "semester": attrs["semester"],
                "section": attrs["section"],
                "roll_number": attrs["roll_number"],
                "erp_id": attrs["erp_id"],
                "reasons": match_reasons,
            })
        else:
            valid_count += 1
            preview_rows.append({
                "row_number": idx,
                "status": "NEW",
                "record_type": attrs["record_type"],
                "role": attrs["role"],
                "full_name": attrs["full_name"],
                "email": attrs["email"],
                "department_id": str(dept.id) if dept else None,
                "department": dept_code,
                "dept_name_raw": attrs["dept_raw"] or None,
                "auto_create_dept": auto_create_dept,
                "roll_number": attrs["roll_number"],
                "erp_id": attrs["erp_id"],
                "class_name": attrs["class_name"],
                "semester": attrs["semester"],
                "section": attrs["section"],
                "phone": attrs["phone"],
                "admission_status": attrs["admission_status"],
                "designation": attrs["designation"],
                "max_groups": attrs["max_groups"],
            })

    batch.valid_rows = valid_count
    batch.invalid_rows = invalid_count
    batch.duplicate_rows = dup_count
    batch.preview_rows = _sort_preview_rows(preview_rows)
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
    sorted_rows = _sort_preview_rows(list(batch.preview_rows or []))
    return UploadBatchDetailOut(
        **UploadBatchOut.model_validate(batch).model_dump(),
        preview_rows=sorted_rows,
        errors=[UploadErrorOut.model_validate(e) for e in errs],
        duplicates=dup_outs,
        summary_breakdown=_build_summary_breakdown(sorted_rows),
    )


@router.get("/imports/batches", response_model=list[UploadBatchOut])
def list_import_batches(
    current_user: User = Depends(require_permission("erp.import")),
    db: Session = Depends(get_db),
) -> list[UploadBatchOut]:
    rows = list(db.scalars(select(UploadBatch).order_by(UploadBatch.created_at.desc()).limit(200)).all())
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


@router.delete("/imports/batches/{batch_id}")
def delete_import_batch(
    batch_id: uuid.UUID,
    current_user: User = Depends(require_permission("erp.import")),
    db: Session = Depends(get_db),
) -> dict:
    batch = db.get(UploadBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found.")
    fname = batch.file_name
    db.execute(delete(UploadError).where(UploadError.batch_id == batch.id))
    db.execute(delete(DuplicateCandidate).where(DuplicateCandidate.batch_id == batch.id))
    db.delete(batch)
    record_audit(
        db,
        actor_id=current_user.id,
        action="ERP_IMPORT_BATCH_DELETED",
        target_type="upload_batch",
        target_id=str(batch_id),
        details=f"Deleted import history batch {fname}",
    )
    db.commit()
    return {"deleted": True, "id": str(batch_id), "file_name": fname}


@router.patch("/imports/batches/{batch_id}/rows/{row_number}", response_model=UploadBatchDetailOut)
def update_preview_row(
    batch_id: uuid.UUID,
    row_number: int,
    payload: UploadErrorFixRequest,
    current_user: User = Depends(require_permission("erp.import")),
    db: Session = Depends(get_db),
) -> UploadBatchDetailOut:
    batch = db.get(UploadBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found.")
    if batch.status == "COMPLETED":
        raise HTTPException(status_code=409, detail="Cannot edit rows of a completed import batch.")

    existing_rows = list(batch.preview_rows or [])
    target = next((r for r in existing_rows if int(r.get("row_number") or -1) == row_number), None)
    if not target:
        raise HTTPException(status_code=404, detail="Preview row not found.")

    base = {
        "full_name": target.get("full_name") or "",
        "email": target.get("email") or "",
        "roll_number": target.get("roll_number") or "",
        "erp_id": target.get("erp_id") or "",
        "department": target.get("dept_name_raw") or target.get("department") or "",
        "class_name": target.get("class_name") or "",
        "semester": target.get("semester") or "",
        "section": target.get("section") or "",
        "phone": target.get("phone") or "",
        "role": target.get("role") or target.get("record_type") or ("MENTOR" if batch.import_type in {"MENTOR", "FACULTY"} else "STUDENT"),
        "designation": target.get("designation") or "",
        "max_groups": target.get("max_groups") or 4,
        "admission_status": target.get("admission_status") or "REGULAR",
    }
    for k, v in payload.model_dump(exclude_none=True).items():
        base[k] = v

    db.execute(delete(UploadError).where(UploadError.batch_id == batch.id, UploadError.row_number == row_number))
    db.execute(delete(DuplicateCandidate).where(DuplicateCandidate.batch_id == batch.id, DuplicateCandidate.row_number == row_number))
    db.flush()

    ctx = _build_lookup_context(db)
    norm = _normalize_row({k: str(v) for k, v in base.items() if v is not None}, {})
    attrs = _extract_row_attrs(norm, batch.import_type)
    dept, dept_code, auto_create_dept, row_errors, matched_user, match_reasons = _evaluate_row(db, attrs, ctx)

    rows = [r for r in existing_rows if int(r.get("row_number") or -1) != row_number]
    if row_errors:
        for field_name, msg in row_errors:
            db.add(UploadError(batch_id=batch.id, row_number=row_number, field_name=field_name, error_message=msg, raw_row=base))
        rows.append({
            "row_number": row_number,
            "status": "INVALID",
            "record_type": attrs["record_type"],
            "role": attrs["role"],
            "full_name": attrs["full_name"],
            "email": attrs["email"],
            "department": dept_code,
            "dept_name_raw": attrs["dept_raw"] or None,
            "auto_create_dept": auto_create_dept,
            "class_name": attrs["class_name"],
            "semester": attrs["semester"],
            "section": attrs["section"],
            "roll_number": attrs["roll_number"],
            "erp_id": attrs["erp_id"],
            "phone": attrs["phone"],
            "designation": attrs["designation"],
            "errors": [m for _, m in row_errors],
        })
    elif matched_user:
        db.add(
            DuplicateCandidate(
                batch_id=batch.id,
                row_number=row_number,
                existing_user_id=matched_user.id,
                incoming_data={**base, "record_type": attrs["record_type"], "department_id": str(dept.id) if dept else None, "department_code": dept_code, "auto_create_dept": auto_create_dept},
                match_reasons=match_reasons,
                resolution_status="PENDING",
            )
        )
        rows.append({
            "row_number": row_number,
            "status": "DUPLICATE",
            "resolution_status": "PENDING",
            "record_type": attrs["record_type"],
            "role": attrs["role"],
            "full_name": attrs["full_name"],
            "email": attrs["email"],
            "department_id": str(dept.id) if dept else None,
            "department": dept_code,
            "dept_name_raw": attrs["dept_raw"] or None,
            "auto_create_dept": auto_create_dept,
            "class_name": attrs["class_name"],
            "semester": attrs["semester"],
            "section": attrs["section"],
            "roll_number": attrs["roll_number"],
            "erp_id": attrs["erp_id"],
            "phone": attrs["phone"],
            "designation": attrs["designation"],
            "reasons": match_reasons,
        })
    else:
        rows.append({
            "row_number": row_number,
            "status": "NEW",
            "record_type": attrs["record_type"],
            "role": attrs["role"],
            "full_name": attrs["full_name"],
            "email": attrs["email"],
            "department_id": str(dept.id) if dept else None,
            "department": dept_code,
            "dept_name_raw": attrs["dept_raw"] or None,
            "auto_create_dept": auto_create_dept,
            "roll_number": attrs["roll_number"],
            "erp_id": attrs["erp_id"],
            "class_name": attrs["class_name"],
            "semester": attrs["semester"],
            "section": attrs["section"],
            "phone": attrs["phone"],
            "admission_status": attrs["admission_status"],
            "designation": attrs["designation"],
            "max_groups": attrs["max_groups"],
        })

    batch.preview_rows = rows
    _recompute_batch_counts(db, batch)
    record_audit(db, actor_id=current_user.id, action="IMPORT_PREVIEW_ROW_EDITED", target_type="upload_batch", target_id=str(batch.id), new_value={"row_number": row_number})
    db.commit()
    db.refresh(batch)
    return _serialize_batch_detail(db, batch)


@router.delete("/imports/batches/{batch_id}/rows/{row_number}", response_model=UploadBatchDetailOut)
def delete_preview_row(
    batch_id: uuid.UUID,
    row_number: int,
    current_user: User = Depends(require_permission("erp.import")),
    db: Session = Depends(get_db),
) -> UploadBatchDetailOut:
    batch = db.get(UploadBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found.")
    if batch.status == "COMPLETED":
        raise HTTPException(status_code=409, detail="Cannot remove rows from a completed import batch.")

    existing_rows = list(batch.preview_rows or [])
    if not any(int(r.get("row_number") or -1) == row_number for r in existing_rows):
        raise HTTPException(status_code=404, detail="Preview row not found.")

    db.execute(delete(UploadError).where(UploadError.batch_id == batch.id, UploadError.row_number == row_number))
    db.execute(delete(DuplicateCandidate).where(DuplicateCandidate.batch_id == batch.id, DuplicateCandidate.row_number == row_number))
    batch.preview_rows = [
        ({**r, "status": "REMOVED"} if int(r.get("row_number") or -1) == row_number else r)
        for r in existing_rows
    ]
    _recompute_batch_counts(db, batch)
    record_audit(db, actor_id=current_user.id, action="IMPORT_PREVIEW_ROW_DELETED", target_type="upload_batch", target_id=str(batch.id), new_value={"row_number": row_number})
    db.commit()
    db.refresh(batch)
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
    writer.writerow(["row_number", "field_name", "error_message", "full_name", "email", "roll_number", "department", "class_name", "semester", "section", "role", "phone", "designation"])
    for e in errs:
        raw = e.raw_row or {}
        writer.writerow([
            e.row_number,
            e.field_name or "",
            e.error_message,
            raw.get("full_name", ""),
            raw.get("email", ""),
            raw.get("roll_number", ""),
            raw.get("department", ""),
            raw.get("class_name", ""),
            raw.get("semester", ""),
            raw.get("section", ""),
            raw.get("role", ""),
            raw.get("phone", ""),
            raw.get("designation", ""),
        ])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="import_errors_{batch.id}.csv"', "X-Content-Type-Options": "nosniff"},
    )


@router.post("/imports/batches/{batch_id}/errors/{error_id}/fix", response_model=UploadBatchDetailOut)
def fix_import_error_row(
    batch_id: uuid.UUID,
    error_id: uuid.UUID,
    payload: UploadErrorFixRequest,
    current_user: User = Depends(require_permission("erp.import")),
    db: Session = Depends(get_db),
) -> UploadBatchDetailOut:
    batch = db.get(UploadBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found.")
    if batch.status == "COMPLETED":
        raise HTTPException(status_code=409, detail="Cannot edit rows of a completed import batch.")
    err = db.get(UploadError, error_id)
    if not err or err.batch_id != batch.id:
        raise HTTPException(status_code=404, detail="Error row not found.")

    row_num = err.row_number
    merged = dict(err.raw_row or {})
    updates = payload.model_dump(exclude_none=True)
    for k, v in updates.items():
        merged[k] = v

    # Remove old errors for this row_number before re-validating
    db.execute(delete(UploadError).where(UploadError.batch_id == batch.id, UploadError.row_number == row_num))
    db.flush()

    ctx = _build_lookup_context(db)
    norm = _normalize_row({k: str(v) for k, v in merged.items() if v is not None}, {})
    attrs = _extract_row_attrs(norm, batch.import_type)
    dept, dept_code, auto_create_dept, row_errors, matched_user, match_reasons = _evaluate_row(db, attrs, ctx)

    rows = [r for r in (batch.preview_rows or []) if int(r.get("row_number") or -1) != row_num]
    if row_errors:
        for field_name, msg in row_errors:
            db.add(
                UploadError(
                    batch_id=batch.id,
                    row_number=row_num,
                    field_name=field_name,
                    error_message=msg,
                    raw_row=merged,
                )
            )
        rows.append({
            "row_number": row_num,
            "status": "INVALID",
            "record_type": attrs["record_type"],
            "role": attrs["role"],
            "full_name": attrs["full_name"],
            "email": attrs["email"],
            "department": dept_code,
            "dept_name_raw": attrs["dept_raw"] or None,
            "auto_create_dept": auto_create_dept,
            "class_name": attrs["class_name"],
            "semester": attrs["semester"],
            "section": attrs["section"],
            "roll_number": attrs["roll_number"],
            "erp_id": attrs["erp_id"],
            "errors": [m for _, m in row_errors],
        })
    elif matched_user:
        db.add(
            DuplicateCandidate(
                batch_id=batch.id,
                row_number=row_num,
                existing_user_id=matched_user.id,
                incoming_data={
                    **merged,
                    "record_type": attrs["record_type"],
                    "department_id": str(dept.id) if dept else None,
                    "department_code": dept_code,
                    "auto_create_dept": auto_create_dept,
                },
                match_reasons=match_reasons,
                resolution_status="PENDING",
            )
        )
        rows.append({
            "row_number": row_num,
            "status": "DUPLICATE",
            "resolution_status": "PENDING",
            "record_type": attrs["record_type"],
            "role": attrs["role"],
            "full_name": attrs["full_name"],
            "email": attrs["email"],
            "department_id": str(dept.id) if dept else None,
            "department": dept_code,
            "dept_name_raw": attrs["dept_raw"] or None,
            "auto_create_dept": auto_create_dept,
            "class_name": attrs["class_name"],
            "semester": attrs["semester"],
            "section": attrs["section"],
            "roll_number": attrs["roll_number"],
            "erp_id": attrs["erp_id"],
            "reasons": match_reasons,
        })
    else:
        rows.append({
            "row_number": row_num,
            "status": "NEW",
            "record_type": attrs["record_type"],
            "role": attrs["role"],
            "full_name": attrs["full_name"],
            "email": attrs["email"],
            "department_id": str(dept.id) if dept else None,
            "department": dept_code,
            "dept_name_raw": attrs["dept_raw"] or None,
            "auto_create_dept": auto_create_dept,
            "roll_number": attrs["roll_number"],
            "erp_id": attrs["erp_id"],
            "class_name": attrs["class_name"],
            "semester": attrs["semester"],
            "section": attrs["section"],
            "phone": attrs["phone"],
            "admission_status": attrs["admission_status"],
            "designation": attrs["designation"],
            "max_groups": attrs["max_groups"],
        })

    batch.preview_rows = rows
    _recompute_batch_counts(db, batch)
    record_audit(
        db,
        actor_id=current_user.id,
        action="IMPORT_ERROR_FIXED",
        target_type="upload_batch",
        target_id=str(batch.id),
        new_value={"row_number": row_num, "remaining_errors": len(row_errors)},
    )
    db.commit()
    db.refresh(batch)
    return _serialize_batch_detail(db, batch)


@router.delete("/imports/batches/{batch_id}/errors/{error_id}", response_model=UploadBatchDetailOut)
def delete_import_error_row(
    batch_id: uuid.UUID,
    error_id: uuid.UUID,
    current_user: User = Depends(require_permission("erp.import")),
    db: Session = Depends(get_db),
) -> UploadBatchDetailOut:
    batch = db.get(UploadBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found.")
    if batch.status == "COMPLETED":
        raise HTTPException(status_code=409, detail="Cannot remove rows from a completed import batch.")
    err = db.get(UploadError, error_id)
    if not err or err.batch_id != batch.id:
        raise HTTPException(status_code=404, detail="Error row not found.")

    row_num = err.row_number
    db.execute(delete(UploadError).where(UploadError.batch_id == batch.id, UploadError.row_number == row_num))
    rows = []
    for r in batch.preview_rows or []:
        if int(r.get("row_number") or -1) == row_num:
            rows.append({**r, "status": "REMOVED"})
        else:
            rows.append(r)
    batch.preview_rows = rows
    _recompute_batch_counts(db, batch)
    db.commit()
    db.refresh(batch)
    return _serialize_batch_detail(db, batch)


@router.post("/imports/batches/{batch_id}/errors/bulk-action", response_model=UploadBatchDetailOut)
def bulk_action_import_errors(
    batch_id: uuid.UUID,
    payload: BulkErrorActionRequest,
    current_user: User = Depends(require_permission("erp.import")),
    db: Session = Depends(get_db),
) -> UploadBatchDetailOut:
    batch = db.get(UploadBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found.")
    if batch.status == "COMPLETED":
        raise HTTPException(status_code=409, detail="Cannot modify a completed import batch.")

    errs = list(db.scalars(select(UploadError).where(UploadError.batch_id == batch.id)).all())
    if not errs:
        return _serialize_batch_detail(db, batch)

    if payload.action == "DELETE_ALL":
        err_row_nums = {e.row_number for e in errs}
        db.execute(delete(UploadError).where(UploadError.batch_id == batch.id))
        rows = [
            ({**r, "status": "REMOVED"} if int(r.get("row_number") or -1) in err_row_nums else r)
            for r in (batch.preview_rows or [])
        ]
        batch.preview_rows = rows
        _recompute_batch_counts(db, batch)
        record_audit(
            db,
            actor_id=current_user.id,
            action="IMPORT_ERRORS_CLEARED",
            target_type="upload_batch",
            target_id=str(batch.id),
            details=f"Removed {len(err_row_nums)} invalid rows",
        )
        db.commit()
        db.refresh(batch)
        return _serialize_batch_detail(db, batch)

    # Group errors by row_number and apply auto-fix / defaults
    grouped_raw: dict[int, dict] = {}
    for e in errs:
        if e.row_number not in grouped_raw:
            grouped_raw[e.row_number] = dict(e.raw_row or {})

    db.execute(delete(UploadError).where(UploadError.batch_id == batch.id))
    db.flush()
    ctx = _build_lookup_context(db)
    rows = [r for r in (batch.preview_rows or []) if int(r.get("row_number") or -1) not in grouped_raw]

    for row_num, raw in grouped_raw.items():
        if payload.action == "AUTO_TRIM_EMAILS":
            em = str(raw.get("email") or "").strip().lower().replace(" ", "").rstrip(".,;")
            raw["email"] = em
        elif payload.action == "APPLY_DEFAULTS":
            if payload.department and not str(raw.get("department") or "").strip():
                raw["department"] = payload.department.strip()
            if payload.class_name and not str(raw.get("class_name") or "").strip():
                raw["class_name"] = payload.class_name.strip()
            if payload.semester and not str(raw.get("semester") or "").strip():
                raw["semester"] = payload.semester.strip()
            if payload.section and not str(raw.get("section") or "").strip():
                raw["section"] = payload.section.strip()
            if payload.role and not str(raw.get("role") or "").strip():
                raw["role"] = payload.role.strip().upper()

        norm = _normalize_row({k: str(v) for k, v in raw.items() if v is not None}, {})
        attrs = _extract_row_attrs(norm, batch.import_type)
        dept, dept_code, auto_create_dept, row_errors, matched_user, match_reasons = _evaluate_row(db, attrs, ctx)
        if row_errors:
            for field_name, msg in row_errors:
                db.add(UploadError(batch_id=batch.id, row_number=row_num, field_name=field_name, error_message=msg, raw_row=raw))
            rows.append({
                "row_number": row_num,
                "status": "INVALID",
                "record_type": attrs["record_type"],
                "role": attrs["role"],
                "full_name": attrs["full_name"],
                "email": attrs["email"],
                "department": dept_code,
                "dept_name_raw": attrs["dept_raw"] or None,
                "auto_create_dept": auto_create_dept,
                "class_name": attrs["class_name"],
                "semester": attrs["semester"],
                "section": attrs["section"],
                "roll_number": attrs["roll_number"],
                "erp_id": attrs["erp_id"],
                "errors": [m for _, m in row_errors],
            })
        elif matched_user:
            db.add(
                DuplicateCandidate(
                    batch_id=batch.id,
                    row_number=row_num,
                    existing_user_id=matched_user.id,
                    incoming_data={**raw, "record_type": attrs["record_type"], "department_id": str(dept.id) if dept else None, "department_code": dept_code},
                    match_reasons=match_reasons,
                    resolution_status="PENDING",
                )
            )
            rows.append({
                "row_number": row_num,
                "status": "DUPLICATE",
                "resolution_status": "PENDING",
                "record_type": attrs["record_type"],
                "role": attrs["role"],
                "full_name": attrs["full_name"],
                "email": attrs["email"],
                "department_id": str(dept.id) if dept else None,
                "department": dept_code,
                "dept_name_raw": attrs["dept_raw"] or None,
                "auto_create_dept": auto_create_dept,
                "class_name": attrs["class_name"],
                "semester": attrs["semester"],
                "section": attrs["section"],
                "roll_number": attrs["roll_number"],
                "erp_id": attrs["erp_id"],
                "reasons": match_reasons,
            })
        else:
            rows.append({
                "row_number": row_num,
                "status": "NEW",
                "record_type": attrs["record_type"],
                "role": attrs["role"],
                "full_name": attrs["full_name"],
                "email": attrs["email"],
                "department_id": str(dept.id) if dept else None,
                "department": dept_code,
                "dept_name_raw": attrs["dept_raw"] or None,
                "auto_create_dept": auto_create_dept,
                "roll_number": attrs["roll_number"],
                "erp_id": attrs["erp_id"],
                "class_name": attrs["class_name"],
                "semester": attrs["semester"],
                "section": attrs["section"],
                "phone": attrs["phone"],
                "admission_status": attrs["admission_status"],
                "designation": attrs["designation"],
                "max_groups": attrs["max_groups"],
            })

    batch.preview_rows = rows
    _recompute_batch_counts(db, batch)
    db.commit()
    db.refresh(batch)
    return _serialize_batch_detail(db, batch)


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
    batch = db.get(UploadBatch, cand.batch_id)
    ex_user = db.get(User, cand.existing_user_id) if cand.existing_user_id else None
    ex_sp = db.scalar(select(StudentProfile).where(StudentProfile.user_id == ex_user.id)) if ex_user else None

    out = DuplicateCandidateOut(
        id=cand.id,
        row_number=cand.row_number,
        existing_user_id=cand.existing_user_id,
        existing_name=ex_user.full_name if ex_user else None,
        existing_email=ex_user.email if ex_user else None,
        existing_roll_number=ex_sp.roll_number if ex_sp else None,
        incoming_data=cand.incoming_data,
        match_reasons=list(cand.match_reasons or []),
        resolution_status="DELETED" if payload.action == "DELETE" else "",
        resolution_note=payload.note,
    )

    if payload.action == "DELETE":
        row_num = cand.row_number
        db.delete(cand)
        if batch:
            rows = [
                ({**r, "status": "REMOVED", "resolution_status": "DELETED"} if int(r.get("row_number") or -1) == row_num else r)
                for r in (batch.preview_rows or [])
            ]
            batch.preview_rows = rows
            db.flush()
            _recompute_batch_counts(db, batch)
        record_audit(
            db,
            actor_id=current_user.id,
            action="IMPORT_DUPLICATE_DELETED",
            target_type="duplicate_candidate",
            target_id=str(candidate_id),
            details=f"Removed duplicate candidate row #{row_num} from batch",
        )
        db.commit()
        return out

    status_map = {"MERGE": "MERGED", "SKIP": "SKIPPED", "CREATE_NEW": "CREATED_NEW"}
    cand.resolution_status = status_map[payload.action]
    cand.resolved_by = current_user.id
    cand.resolved_at = datetime.now(timezone.utc)
    cand.resolution_note = payload.note
    if batch:
        rows = [
            ({**r, "resolution_status": cand.resolution_status} if int(r.get("row_number") or -1) == cand.row_number else r)
            for r in (batch.preview_rows or [])
        ]
        batch.preview_rows = rows
        flag_modified(batch, "preview_rows")
    record_audit(
        db,
        actor_id=current_user.id,
        action="IMPORT_DUPLICATE_RESOLVED",
        target_type="duplicate_candidate",
        target_id=str(cand.id),
        new_value={"resolution_status": cand.resolution_status, "note": payload.note},
    )
    db.commit()
    out.resolution_status = cand.resolution_status
    return out


def _ensure_faculty_role(
    db: Session,
    user: User,
    dept_id: uuid.UUID | None,
    academic_year_id: uuid.UUID | None = None,
) -> None:
    """Guarantee every faculty/HOD/coordinator import is active in guide preferences & allocations."""
    fac_role = _get_role_or_400(db, "MENTOR")
    # Reuse any matching (user_id, role_id, dept_id) row first to satisfy UniqueConstraint
    same_dept_row = db.scalar(
        select(UserRoleAssignment).where(
            UserRoleAssignment.user_id == user.id,
            UserRoleAssignment.role_id == fac_role.id,
            UserRoleAssignment.department_id == dept_id,
        )
    )
    if same_dept_row:
        same_dept_row.valid_to = None
        if academic_year_id and not same_dept_row.academic_year_id:
            same_dept_row.academic_year_id = academic_year_id
        return
    existing = db.scalar(
        select(UserRoleAssignment).where(
            UserRoleAssignment.user_id == user.id,
            UserRoleAssignment.role_id == fac_role.id,
            UserRoleAssignment.valid_to.is_(None),
        )
    )
    if not existing:
        has_primary = bool(
            db.scalar(
                select(UserRoleAssignment.id).where(
                    UserRoleAssignment.user_id == user.id,
                    UserRoleAssignment.is_primary.is_(True),
                    UserRoleAssignment.valid_to.is_(None),
                )
            )
        )
        db.add(
            UserRoleAssignment(
                user_id=user.id,
                role_id=fac_role.id,
                department_id=dept_id,
                academic_year_id=academic_year_id,
                is_primary=not has_primary,
            )
        )
    elif dept_id is not None and existing.department_id != dept_id:
        existing.department_id = dept_id


def _sync_user_department_roles(
    db: Session,
    user: User,
    dept_id: uuid.UUID | None,
) -> None:
    if dept_id is None:
        return
    assignments = list(
        db.scalars(
            select(UserRoleAssignment).where(
                UserRoleAssignment.user_id == user.id,
                UserRoleAssignment.valid_to.is_(None),
            )
        ).all()
    )
    for ra in assignments:
        if ra.department_id == dept_id:
            continue
        conflict = db.scalar(
            select(UserRoleAssignment.id).where(
                UserRoleAssignment.user_id == user.id,
                UserRoleAssignment.role_id == ra.role_id,
                UserRoleAssignment.department_id == dept_id,
                UserRoleAssignment.id != ra.id,
            )
        )
        if not conflict:
            ra.department_id = dept_id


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

    inserted = 0
    updated = 0
    failed = 0
    created_org = {"departments": 0, "batches": 0, "divisions": 0}
    sorted_items = _sort_preview_rows(list(batch.preview_rows or []))

    for item in sorted_items:
        if item.get("status") != "NEW":
            continue
        email = str(item.get("email") or "").lower()
        if not email or db.scalar(select(User).where(User.email == email)):
            failed += 1
            continue
        raw_rec_type = str(item.get("record_type") or ("MENTOR" if batch.import_type in {"MENTOR", "FACULTY"} else "STUDENT")).upper()
        rec_type = "MENTOR" if raw_rec_type == "FACULTY" else raw_rec_type
        role_name = str(item.get("role") or rec_type).upper()
        if role_name == "FACULTY":
            role_name = "MENTOR"
        if role_name not in {"STUDENT", "MENTOR", "HOD", "COORDINATOR"}:
            role_name = rec_type
        role = _get_role_or_400(db, role_name)

        dept_id = uuid.UUID(item["department_id"]) if item.get("department_id") else None
        resolved_dept_id, resolved_batch_id = _ensure_org_records(
            db,
            dept_id=dept_id,
            dept_code=item.get("department"),
            dept_name_raw=item.get("dept_name_raw") or item.get("department"),
            class_name=item.get("class_name"),
            semester=item.get("semester"),
            section=item.get("section"),
            academic_year_id=batch.academic_year_id,
            created_counters=created_org,
        )

        user = User(
            email=email,
            full_name=item["full_name"],
            password_hash=hash_password(secrets.token_urlsafe(12)),
            status=UserStatus.ACTIVE,
            department_id=resolved_dept_id,
            phone=item.get("phone"),
            is_email_verified=False,
        )
        db.add(user)
        db.flush()
        _issue_password_setup_link(db, user)
        db.add(UserRoleAssignment(user_id=user.id, role_id=role.id, department_id=resolved_dept_id, academic_year_id=batch.academic_year_id, is_primary=True))
        db.flush()
        if rec_type == "STUDENT":
            db.add(
                StudentProfile(
                    user_id=user.id,
                    roll_number=item.get("roll_number") or f"ERP-{str(user.id)[:8]}",
                    department_id=resolved_dept_id,
                    batch_id=resolved_batch_id,
                    class_name=item.get("class_name"),
                    semester=item.get("semester"),
                    section=item.get("section"),
                    erp_id=item.get("erp_id") or None,
                    admission_status=item.get("admission_status") or "REGULAR",
                )
            )
        else:
            _ensure_faculty_role(db, user, resolved_dept_id, batch.academic_year_id)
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
        raw_rec_type = str(data.get("record_type") or ("MENTOR" if batch.import_type in {"MENTOR", "FACULTY"} else "STUDENT")).upper()
        rec_type = "MENTOR" if raw_rec_type == "FACULTY" else raw_rec_type
        dept_id = uuid.UUID(data["department_id"]) if data.get("department_id") else None
        if cand.resolution_status == "MERGED" and cand.existing_user_id:
            ex = db.get(User, cand.existing_user_id)
            if ex:
                resolved_dept_id, resolved_batch_id = _ensure_org_records(
                    db,
                    dept_id=dept_id or ex.department_id,
                    dept_code=data.get("department_code") or data.get("department"),
                    dept_name_raw=data.get("department"),
                    class_name=_normalize_class_name(data.get("class_name")),
                    semester=_normalize_semester(data.get("semester")),
                    section=_normalize_section(data.get("section")),
                    academic_year_id=batch.academic_year_id,
                    created_counters=created_org,
                )
                ex.full_name = data.get("full_name") or ex.full_name
                if data.get("phone"):
                    ex.phone = data["phone"]
                if resolved_dept_id:
                    ex.department_id = resolved_dept_id
                    _sync_user_department_roles(db, ex, resolved_dept_id)
                if rec_type == "STUDENT":
                    sp = db.scalar(select(StudentProfile).where(StudentProfile.user_id == ex.id))
                    if sp:
                        if data.get("roll_number"):
                            sp.roll_number = data["roll_number"]
                        if resolved_batch_id:
                            sp.batch_id = resolved_batch_id
                        if data.get("class_name"):
                            sp.class_name = _normalize_class_name(data["class_name"])
                        if data.get("semester"):
                            sp.semester = _normalize_semester(data["semester"])
                        if data.get("section"):
                            sp.section = _normalize_section(data["section"])
                    else:
                        db.add(
                            StudentProfile(
                                user_id=ex.id,
                                roll_number=data.get("roll_number") or f"ERP-{str(ex.id)[:8]}",
                                department_id=resolved_dept_id,
                                batch_id=resolved_batch_id,
                                class_name=_normalize_class_name(data.get("class_name")),
                                semester=_normalize_semester(data.get("semester")),
                                section=_normalize_section(data.get("section")),
                                erp_id=data.get("erp_id") or None,
                                admission_status=data.get("admission_status") or "REGULAR",
                            )
                        )
                else:
                    _ensure_faculty_role(db, ex, resolved_dept_id, batch.academic_year_id)
                    fp = db.scalar(select(FacultyProfile).where(FacultyProfile.user_id == ex.id))
                    if fp:
                        if data.get("designation"):
                            fp.designation = data["designation"]
                        if data.get("erp_id"):
                            fp.faculty_code = data["erp_id"]
                    else:
                        db.add(
                            FacultyProfile(
                                user_id=ex.id,
                                faculty_code=data.get("erp_id") or None,
                                designation=data.get("designation") or "Assistant Professor",
                                max_groups=int(data.get("max_groups") or 4) if str(data.get("max_groups") or "").isdigit() else 4,
                            )
                        )
                updated += 1
        elif cand.resolution_status == "CREATED_NEW":
            email = str(data.get("email") or "").lower()
            if email and not db.scalar(select(User).where(User.email == email)):
                role_name = str(data.get("role") or rec_type).upper()
                if role_name == "FACULTY":
                    role_name = "MENTOR"
                if role_name not in {"STUDENT", "MENTOR", "HOD", "COORDINATOR"}:
                    role_name = rec_type
                role = _get_role_or_400(db, role_name)
                resolved_dept_id, resolved_batch_id = _ensure_org_records(
                    db,
                    dept_id=dept_id,
                    dept_code=data.get("department_code") or data.get("department"),
                    dept_name_raw=data.get("department"),
                    class_name=_normalize_class_name(data.get("class_name")),
                    semester=_normalize_semester(data.get("semester")),
                    section=_normalize_section(data.get("section")),
                    academic_year_id=batch.academic_year_id,
                    created_counters=created_org,
                )
                u = User(
                    email=email,
                    full_name=data.get("full_name") or "Imported User",
                    password_hash=hash_password(secrets.token_urlsafe(12)),
                    status=UserStatus.ACTIVE,
                    department_id=resolved_dept_id,
                    phone=data.get("phone") or None,
                )
                db.add(u)
                db.flush()
                _issue_password_setup_link(db, u)
                db.add(UserRoleAssignment(user_id=u.id, role_id=role.id, department_id=resolved_dept_id, academic_year_id=batch.academic_year_id, is_primary=True))
                db.flush()
                if rec_type == "STUDENT":
                    db.add(
                        StudentProfile(
                            user_id=u.id,
                            roll_number=data.get("roll_number") or f"ERP-{str(u.id)[:8]}",
                            department_id=resolved_dept_id,
                            batch_id=resolved_batch_id,
                            class_name=_normalize_class_name(data.get("class_name")),
                            semester=_normalize_semester(data.get("semester")),
                            section=_normalize_section(data.get("section")),
                            erp_id=data.get("erp_id") or None,
                            admission_status=data.get("admission_status") or "REGULAR",
                        )
                    )
                else:
                    _ensure_faculty_role(db, u, resolved_dept_id, batch.academic_year_id)
                    db.add(
                        FacultyProfile(
                            user_id=u.id,
                            faculty_code=data.get("erp_id") or None,
                            designation=data.get("designation") or "Assistant Professor",
                            max_groups=int(data.get("max_groups") or 4) if str(data.get("max_groups") or "").isdigit() else 4,
                        )
                    )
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
        new_value={"inserted": inserted, "updated": updated, "failed": failed, "auto_created": created_org},
    )
    db.commit()
    db.refresh(batch)
    return UploadBatchOut.model_validate(batch)


# ---------------------------------------------------------------------------
# Existing Students & Faculty Directory + Safe Removal
# ---------------------------------------------------------------------------


@router.post("/directory", response_model=DirectoryUserOut, status_code=status.HTTP_201_CREATED)
def create_directory_user(
    payload: DirectoryUserCreateRequest,
    current_user: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
) -> DirectoryUserOut:
    email = payload.email.strip().lower()
    if not _EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Valid email address is required.")
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    if payload.role == "STUDENT" and not (payload.roll_number and payload.roll_number.strip()):
        raise HTTPException(status_code=400, detail="Roll Number is required for a Student record.")

    dept_raw = (payload.department or "").strip()
    dept_id: uuid.UUID | None = None
    dept_code: str | None = None
    if dept_raw:
        matched = db.scalar(select(Department).where((Department.code.ilike(dept_raw)) | (Department.name.ilike(dept_raw))))
        dept_id = matched.id if matched else None
        dept_code = matched.code if matched else _make_dept_code(dept_raw)

    norm_class = _normalize_class_name(payload.class_name)
    norm_sem = _normalize_semester(payload.semester)
    norm_sec = _normalize_section(payload.section)
    created_org = {"departments": 0, "batches": 0, "divisions": 0}
    resolved_dept_id, resolved_batch_id = _ensure_org_records(
        db,
        dept_id=dept_id,
        dept_code=dept_code,
        dept_name_raw=dept_raw or dept_code,
        class_name=norm_class,
        semester=norm_sem,
        section=norm_sec,
        academic_year_id=None,
        created_counters=created_org,
    )

    if payload.role == "STUDENT" and resolved_dept_id and payload.roll_number:
        dup_roll = db.scalar(
            select(StudentProfile).where(
                StudentProfile.department_id == resolved_dept_id,
                StudentProfile.roll_number.ilike(payload.roll_number.strip()),
            )
        )
        if dup_roll:
            raise HTTPException(status_code=409, detail="Roll Number already exists in this department.")

    role_obj = _get_role_or_400(db, payload.role)
    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(secrets.token_urlsafe(12)),
        status=UserStatus.ACTIVE,
        department_id=resolved_dept_id,
        phone=(payload.phone or "").strip() or None,
        is_email_verified=False,
    )
    db.add(user)
    db.flush()
    _issue_password_setup_link(db, user)
    db.add(UserRoleAssignment(user_id=user.id, role_id=role_obj.id, department_id=resolved_dept_id, is_primary=True))

    sp: StudentProfile | None = None
    fp: FacultyProfile | None = None
    if payload.role == "STUDENT":
        sp = StudentProfile(
            user_id=user.id,
            roll_number=payload.roll_number.strip() if payload.roll_number else f"ERP-{str(user.id)[:8]}",
            department_id=resolved_dept_id,
            batch_id=resolved_batch_id,
            class_name=norm_class,
            semester=norm_sem,
            section=norm_sec,
            erp_id=(payload.erp_id or "").strip() or None,
            admission_status=(payload.admission_status or "REGULAR").strip().upper(),
        )
        db.add(sp)
    else:
        fp = FacultyProfile(
            user_id=user.id,
            faculty_code=(payload.erp_id or "").strip() or None,
            designation=(payload.designation or "Assistant Professor").strip(),
            max_groups=payload.max_groups,
        )
        db.add(fp)

    record_audit(
        db,
        actor_id=current_user.id,
        action="DIRECTORY_USER_CREATED",
        target_type="user",
        target_id=str(user.id),
        new_value={"email": user.email, "role": payload.role, "department": dept_code, "class_name": norm_class, "auto_created": created_org},
        details=f"Inserted single {payload.role} {user.email}",
    )
    db.commit()
    db.refresh(user)
    dept_obj = db.get(Department, resolved_dept_id) if resolved_dept_id else None
    return DirectoryUserOut(
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        phone=user.phone,
        role=payload.role,
        roles=[payload.role],
        status=user.status.value,
        department_id=user.department_id,
        department_code=dept_obj.code if dept_obj else None,
        department_name=dept_obj.name if dept_obj else None,
        roll_number=sp.roll_number if sp else None,
        erp_id=(sp.erp_id if sp and sp.erp_id else (fp.faculty_code if fp else None)),
        class_name=sp.class_name if sp else None,
        semester=sp.semester if sp else None,
        section=sp.section if sp else None,
        designation=fp.designation if fp else None,
        max_groups=fp.max_groups if fp else None,
        admission_status=sp.admission_status if sp else None,
        created_at=user.created_at,
    )


@router.get("/directory", response_model=list[DirectoryUserOut])
def list_directory_users(
    role: str | None = None,
    department: str | None = None,
    class_name: str | None = None,
    section: str | None = None,
    semester: str | None = None,
    q: str | None = None,
    limit: int = 500,
    current_user: User = Depends(require_permission("users.read")),
    db: Session = Depends(get_db),
) -> list[DirectoryUserOut]:
    users = list(
        db.scalars(
            select(User)
            .options(
                selectinload(User.department),
                selectinload(User.role_assignments).selectinload(UserRoleAssignment.role),
                selectinload(User.student_profile),
                selectinload(User.faculty_profile),
            )
            .order_by(User.full_name.asc())
        ).all()
    )
    out: list[DirectoryUserOut] = []
    for u in users:
        roles = [ra.role.name for ra in u.role_assignments if ra.valid_to is None and ra.role]
        primary_role = next(
            (ra.role.name for ra in u.role_assignments if ra.is_primary and ra.valid_to is None and ra.role),
            roles[0] if roles else "STUDENT",
        )
        # Focus directory on students and faculty/academic staff
        if role and role.upper() != "ALL":
            if role.upper() == "MENTOR":
                if not any(r in {"MENTOR", "HOD", "COORDINATOR"} for r in roles):
                    continue
            elif role.upper() not in roles:
                continue
        sp = u.student_profile
        fp = u.faculty_profile
        dept_code = u.department.code if u.department else None
        dept_name = u.department.name if u.department else None
        item = DirectoryUserOut(
            id=u.id,
            full_name=u.full_name,
            email=u.email,
            phone=u.phone,
            role=primary_role,
            roles=roles,
            status=u.status.value,
            department_id=u.department_id,
            department_code=dept_code,
            department_name=dept_name,
            roll_number=sp.roll_number if sp else None,
            erp_id=(sp.erp_id if sp and sp.erp_id else (fp.faculty_code if fp else None)),
            class_name=sp.class_name if sp else None,
            semester=sp.semester if sp else None,
            section=sp.section if sp else None,
            designation=fp.designation if fp else None,
            max_groups=fp.max_groups if fp else None,
            admission_status=sp.admission_status if sp else None,
            created_at=u.created_at,
        )
        if department and department.upper() != "ALL":
            if (dept_code or "").upper() != department.upper() and (dept_name or "").upper() != department.upper():
                continue
        if class_name and class_name.upper() != "ALL":
            if (item.class_name or "").lower() != class_name.lower():
                continue
        if section and section.upper() != "ALL":
            if (item.section or "").upper() != section.upper():
                continue
        if semester and semester.upper() != "ALL":
            if (item.semester or "").upper() != semester.upper():
                continue
        if q:
            ql = q.strip().lower()
            hay = " ".join([
                item.full_name,
                item.email,
                item.roll_number or "",
                item.erp_id or "",
                item.department_code or "",
                item.class_name or "",
                item.section or "",
                item.semester or "",
                item.designation or "",
            ]).lower()
            if ql not in hay:
                continue
        out.append(item)

    out.sort(
        key=lambda x: (
            (x.department_code or "ZZZ").upper(),
            (x.semester or "ZZZ").upper(),
            (x.class_name or "ZZZ").upper(),
            (x.section or "ZZZ").upper(),
            x.role,
            x.full_name.lower(),
        )
    )
    return out[: max(1, min(limit, 1000))]


def _safe_delete_user_records(db: Session, target_user: User) -> None:
    from app.models import (
        Attendance,
        Evaluation,
        Group,
        GroupMember,
        GuideAllocation,
        GuidePreference,
        MeetingLog,
        Notification,
        PrincipalQuery,
        ProjectConnectConsent,
        Feedback,
        Submission,
    )

    uid = target_user.id
    db.execute(delete(PasswordSetupToken).where(PasswordSetupToken.user_id == uid))
    db.execute(delete(DuplicateCandidate).where(DuplicateCandidate.existing_user_id == uid))
    db.execute(delete(Notification).where(Notification.user_id == uid))
    db.execute(delete(Attendance).where(Attendance.student_id == uid))
    db.execute(delete(ProjectConnectConsent).where(ProjectConnectConsent.student_id == uid))
    db.execute(delete(GroupMember).where(GroupMember.user_id == uid))
    db.execute(delete(GuideAllocation).where(GuideAllocation.faculty_id == uid))
    db.execute(delete(GuidePreference).where(GuidePreference.faculty_id == uid))
    db.execute(delete(Submission).where(Submission.submitted_by == uid))
    db.execute(delete(Evaluation).where(Evaluation.evaluator_id == uid))
    db.execute(delete(Feedback).where(Feedback.author_id == uid))
    db.execute(delete(MeetingLog).where(MeetingLog.faculty_id == uid))
    db.execute(delete(PrincipalQuery).where(PrincipalQuery.created_by == uid))
    # Nullify optional references cleanly on SQLite & Postgres
    for g in db.scalars(select(Group).where(Group.leader_id == uid)).all():
        g.leader_id = None
    db.delete(target_user)


@router.patch("/directory/{user_id}", response_model=DirectoryUserOut)
def update_directory_user(
    user_id: uuid.UUID,
    payload: DirectoryUserUpdateRequest,
    current_user: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
) -> DirectoryUserOut:
    target = db.scalar(
        select(User)
        .options(
            selectinload(User.department),
            selectinload(User.role_assignments).selectinload(UserRoleAssignment.role),
            selectinload(User.student_profile),
            selectinload(User.faculty_profile),
        )
        .where(User.id == user_id)
    )
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")

    if payload.email is not None:
        new_email = payload.email.strip().lower()
        if not _EMAIL_RE.match(new_email):
            raise HTTPException(status_code=400, detail="Valid email address is required.")
        conflict = db.scalar(select(User).where(User.email == new_email, User.id != target.id))
        if conflict:
            raise HTTPException(status_code=409, detail="Email is already used by another account.")
        target.email = new_email
    if payload.full_name is not None and payload.full_name.strip():
        target.full_name = payload.full_name.strip()
    if payload.phone is not None:
        target.phone = payload.phone.strip() or None

    created_org = {"departments": 0, "batches": 0, "divisions": 0}
    resolved_dept_id = target.department_id
    resolved_batch_id = None
    norm_class = _normalize_class_name(payload.class_name) if payload.class_name is not None else None
    norm_sem = _normalize_semester(payload.semester) if payload.semester is not None else None
    norm_sec = _normalize_section(payload.section) if payload.section is not None else None

    if payload.department is not None and payload.department.strip():
        dept_raw = payload.department.strip()
        dept_key = dept_raw.lower()
        matched = db.scalar(select(Department).where((Department.code.ilike(dept_key)) | (Department.name.ilike(dept_key))))
        dept_code = matched.code if matched else _make_dept_code(dept_raw)
        resolved_dept_id, resolved_batch_id = _ensure_org_records(
            db,
            dept_id=matched.id if matched else None,
            dept_code=dept_code,
            dept_name_raw=dept_raw,
            class_name=norm_class,
            semester=norm_sem,
            section=norm_sec,
            academic_year_id=None,
            created_counters=created_org,
        )
        target.department_id = resolved_dept_id
        _sync_user_department_roles(db, target, resolved_dept_id)
    elif norm_class or norm_sem or norm_sec:
        resolved_dept_id, resolved_batch_id = _ensure_org_records(
            db,
            dept_id=target.department_id,
            dept_code=target.department.code if target.department else None,
            dept_name_raw=target.department.name if target.department else None,
            class_name=norm_class,
            semester=norm_sem,
            section=norm_sec,
            academic_year_id=None,
            created_counters=created_org,
        )

    roles = [ra.role.name for ra in target.role_assignments if ra.valid_to is None and ra.role]
    primary_role = next(
        (ra.role.name for ra in target.role_assignments if ra.is_primary and ra.valid_to is None and ra.role),
        roles[0] if roles else "STUDENT",
    )

    if target.student_profile or primary_role == "STUDENT":
        sp = target.student_profile
        if not sp:
            sp = StudentProfile(
                user_id=target.id,
                roll_number=(payload.roll_number or f"ERP-{str(target.id)[:8]}").strip(),
                department_id=resolved_dept_id,
            )
            db.add(sp)
            db.flush()
        if payload.roll_number is not None and payload.roll_number.strip():
            sp.roll_number = payload.roll_number.strip()
        if payload.erp_id is not None:
            sp.erp_id = payload.erp_id.strip() or None
        if resolved_dept_id:
            sp.department_id = resolved_dept_id
        if resolved_batch_id:
            sp.batch_id = resolved_batch_id
        if payload.class_name is not None:
            sp.class_name = norm_class
        if payload.semester is not None:
            sp.semester = norm_sem
        if payload.section is not None:
            sp.section = norm_sec
        if payload.admission_status is not None and payload.admission_status.strip():
            sp.admission_status = payload.admission_status.strip().upper()
    if target.faculty_profile or primary_role in {"MENTOR", "HOD", "COORDINATOR"}:
        fp = target.faculty_profile
        if not fp:
            fp = FacultyProfile(user_id=target.id)
            db.add(fp)
            db.flush()
        if payload.erp_id is not None:
            fp.faculty_code = payload.erp_id.strip() or None
        if payload.designation is not None:
            fp.designation = payload.designation.strip() or None
        if payload.max_groups is not None:
            fp.max_groups = payload.max_groups

    record_audit(
        db,
        actor_id=current_user.id,
        action="DIRECTORY_USER_UPDATED",
        target_type="user",
        target_id=str(target.id),
        new_value={"email": target.email, "full_name": target.full_name},
        details=f"Updated directory record for {target.email}",
    )
    db.commit()
    db.refresh(target)
    dept_obj = db.get(Department, target.department_id) if target.department_id else None
    sp = target.student_profile
    fp = target.faculty_profile
    return DirectoryUserOut(
        id=target.id,
        full_name=target.full_name,
        email=target.email,
        phone=target.phone,
        role=primary_role,
        roles=roles,
        status=target.status.value,
        department_id=target.department_id,
        department_code=dept_obj.code if dept_obj else None,
        department_name=dept_obj.name if dept_obj else None,
        roll_number=sp.roll_number if sp else None,
        erp_id=(sp.erp_id if sp and sp.erp_id else (fp.faculty_code if fp else None)),
        class_name=sp.class_name if sp else None,
        semester=sp.semester if sp else None,
        section=sp.section if sp else None,
        designation=fp.designation if fp else None,
        max_groups=fp.max_groups if fp else None,
        admission_status=sp.admission_status if sp else None,
        created_at=target.created_at,
    )


@router.delete("/users/{user_id}")
def delete_user(
    user_id: uuid.UUID,
    current_user: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
) -> dict:
    target_user = db.get(User, user_id)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found.")
    if target_user.id == current_user.id:
        raise HTTPException(status_code=400, detail="Administrators cannot delete their own account.")
    roles = get_role_names(db, target_user)
    if "ADMIN" in roles:
        raise HTTPException(status_code=400, detail="Administrator accounts cannot be deleted from bulk directory.")
    email = target_user.email
    full_name = target_user.full_name
    _safe_delete_user_records(db, target_user)
    record_audit(
        db,
        actor_id=current_user.id,
        action="USER_DELETED_BY_ADMIN",
        target_type="user",
        target_id=str(user_id),
        old_value={"email": email, "full_name": full_name, "roles": roles},
        details=f"Removed user {email} from database",
    )
    db.commit()
    return {"deleted": True, "id": str(user_id), "email": email}


@router.post("/users/bulk-delete")
def bulk_delete_users(
    payload: BulkDeleteUsersRequest,
    current_user: User = Depends(require_permission("users.manage")),
    db: Session = Depends(get_db),
) -> dict:
    deleted_ids: list[str] = []
    skipped: list[dict] = []
    for uid in payload.user_ids:
        if uid == current_user.id:
            skipped.append({"id": str(uid), "reason": "Cannot delete your own account."})
            continue
        target = db.get(User, uid)
        if not target:
            skipped.append({"id": str(uid), "reason": "User not found."})
            continue
        roles = get_role_names(db, target)
        if "ADMIN" in roles:
            skipped.append({"id": str(uid), "reason": "Protected Administrator account."})
            continue
        email = target.email
        _safe_delete_user_records(db, target)
        deleted_ids.append(str(uid))
        record_audit(
            db,
            actor_id=current_user.id,
            action="USER_DELETED_BY_ADMIN",
            target_type="user",
            target_id=str(uid),
            old_value={"email": email, "roles": roles},
            details=f"Bulk removed {email}",
        )
    db.commit()
    return {"deleted_count": len(deleted_ids), "deleted_ids": deleted_ids, "skipped": skipped}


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
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> RetentionSettingsOut:
    return _load_retention_settings(db)


@router.put("/retention/settings", response_model=RetentionSettingsOut)
def update_retention_settings(
    payload: RetentionSettingsOut,
    current_user: User = Depends(require_roles("ADMIN")),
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
    current_user: User = Depends(require_roles("ADMIN")),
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
    current_user: User = Depends(require_roles("ADMIN")),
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
