"""Authentication endpoints: student registration, access requests, login, and profile."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.deps import get_current_user, get_role_names, get_user_primary_group, record_audit, serialize_user
from app.models import Department, LoginRateLimit, PasswordSetupToken, Role, StudentProfile, User, UserRoleAssignment, UserStatus
from app.schemas import AuthResponse, DepartmentPublic, LoginRequest, RegisterStudentRequest, RequestElevatedAccountRequest, SetPasswordRequest, UserPublic
from app.security import create_access_token, hash_password, hash_setup_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])

_RATE_LIMIT_WINDOW_SECONDS = 300
_RATE_LIMIT_MAX_ATTEMPTS = 10
_RATE_LIMIT_LOCK_SECONDS = 300


def _client_ip(request: Request) -> str:
    """Only accept forwarded client IPs from configured trusted proxies."""
    peer = request.client.host if request.client and request.client.host else "unknown"
    trusted = get_settings().trusted_proxy_hosts
    if "*" not in trusted and peer not in trusted:
        return peer
    cf_ip = (request.headers.get("cf-connecting-ip") or "").strip()
    if cf_ip:
        return cf_ip
    hops = [hop.strip() for hop in (request.headers.get("x-forwarded-for") or "").split(",") if hop.strip()]
    for candidate in reversed(hops):
        if candidate not in trusted:
            return candidate
    return hops[0] if hops else peer


def _rate_limit_key(request: Request, email: str) -> str:
    return f"{_client_ip(request)}:{email.lower().strip()}"[:255]


def _load_rate_limit(db: Session, key: str) -> LoginRateLimit | None:
    return db.scalar(select(LoginRateLimit).where(LoginRateLimit.rate_key == key))


def _enforce_login_rate_limit(db: Session, key: str) -> None:
    now = datetime.now(timezone.utc)
    row = _load_rate_limit(db, key)
    if not row:
        return
    if row.locked_until:
        locked = row.locked_until.replace(tzinfo=timezone.utc) if row.locked_until.tzinfo is None else row.locked_until
        if locked > now:
            retry_after = max(1, int((locked - now).total_seconds()))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many failed login attempts. Try again in {retry_after} seconds.",
                headers={"Retry-After": str(retry_after)},
            )
        row.locked_until = None
        row.attempts = []
        db.commit()
        return
    cutoff = (now - timedelta(seconds=_RATE_LIMIT_WINDOW_SECONDS)).timestamp()
    attempts = [ts for ts in (row.attempts or []) if isinstance(ts, (int, float)) and ts >= cutoff]
    if len(attempts) >= _RATE_LIMIT_MAX_ATTEMPTS:
        row.locked_until = now + timedelta(seconds=_RATE_LIMIT_LOCK_SECONDS)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Try again later.",
            headers={"Retry-After": str(_RATE_LIMIT_LOCK_SECONDS)},
        )
    row.attempts = attempts
    db.commit()


def _record_failed_login(db: Session, key: str) -> None:
    now = datetime.now(timezone.utc)
    row = _load_rate_limit(db, key)
    if not row:
        row = LoginRateLimit(rate_key=key, attempts=[])
        db.add(row)
    cutoff = (now - timedelta(seconds=_RATE_LIMIT_WINDOW_SECONDS)).timestamp()
    attempts = [ts for ts in (row.attempts or []) if isinstance(ts, (int, float)) and ts >= cutoff]
    attempts.append(now.timestamp())
    row.attempts = attempts
    if len(attempts) >= _RATE_LIMIT_MAX_ATTEMPTS:
        row.locked_until = now + timedelta(seconds=_RATE_LIMIT_LOCK_SECONDS)
    db.commit()


def _clear_login_failures(db: Session, key: str) -> None:
    row = _load_rate_limit(db, key)
    if row:
        db.delete(row)
        db.commit()


def _assign_role(db: Session, user: User, role_name: str, department_id=None, *, primary: bool = False) -> None:
    role = db.scalar(select(Role).where(Role.name == role_name))
    if not role:
        raise HTTPException(status_code=500, detail=f"Role {role_name} is not configured.")
    existing = db.scalar(select(UserRoleAssignment).where(UserRoleAssignment.user_id == user.id, UserRoleAssignment.role_id == role.id, UserRoleAssignment.department_id == department_id))
    if existing:
        if primary:
            existing.is_primary = True
        return
    db.add(UserRoleAssignment(user_id=user.id, role_id=role.id, department_id=department_id, is_primary=primary))


@router.get("/departments", response_model=list[DepartmentPublic])
def list_public_departments(db: Session = Depends(get_db)) -> list[DepartmentPublic]:
    return list(db.scalars(select(Department).order_by(Department.name.asc())).all())


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register_student(payload: RegisterStudentRequest, db: Session = Depends(get_db)) -> AuthResponse:
    normalized_email = payload.email.lower().strip()
    if db.scalar(select(User).where(User.email == normalized_email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")
    if payload.department_id and not db.get(Department, payload.department_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found.")

    roster_matched = True
    if payload.verify_with_roster:
        roster_matched = False
        if payload.roll_number and payload.department_id:
            existing_prof = db.scalar(
                select(StudentProfile).where(
                    StudentProfile.roll_number == payload.roll_number.strip(),
                    StudentProfile.department_id == payload.department_id,
                )
            )
            if existing_prof:
                roster_matched = True

    account_status = UserStatus.ACTIVE if roster_matched else UserStatus.PENDING

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        status=account_status,
        department_id=payload.department_id,
        phone=payload.phone.strip() if payload.phone else None,
        is_email_verified=False,
    )
    db.add(user)
    db.flush()
    _assign_role(db, user, "STUDENT", payload.department_id, primary=True)

    if payload.roll_number:
        existing_profile = db.scalar(
            select(StudentProfile).where(
                StudentProfile.roll_number == payload.roll_number.strip(),
                StudentProfile.department_id == payload.department_id,
            )
        )
        if not existing_profile:
            db.add(StudentProfile(user_id=user.id, roll_number=payload.roll_number.strip(), department_id=payload.department_id))

    record_audit(
        db,
        actor_id=user.id,
        action="STUDENT_REGISTERED",
        target_type="user",
        target_id=str(user.id),
        details=f"Registered {user.email} (status={account_status.value}, roster_matched={roster_matched})",
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(
        user_id=str(user.id), email=user.email, name=user.full_name,
        roles=get_role_names(db, user), primary_role="STUDENT",
        department_id=str(user.department_id) if user.department_id else None,
        status=user.status.value,
    )
    return AuthResponse(access_token=token, user=serialize_user(db, user))


@router.post("/request-access", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
def request_elevated_access(payload: RequestElevatedAccountRequest, db: Session = Depends(get_db)) -> UserPublic:
    if payload.requested_role not in {"FACULTY", "PRINCIPAL", "HOD", "COORDINATOR"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Requested role is not allowed for self-service.")
    normalized_email = payload.email.lower().strip()
    if db.scalar(select(User).where(User.email == normalized_email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")
    if payload.department_id and not db.get(Department, payload.department_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Department not found.")

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        status=UserStatus.PENDING,
        department_id=payload.department_id,
        phone=payload.phone.strip() if payload.phone else None,
        is_email_verified=False,
    )
    db.add(user)
    db.flush()
    _assign_role(db, user, payload.requested_role, payload.department_id, primary=True)
    record_audit(db, actor_id=user.id, action="ELEVATED_ACCESS_REQUESTED", target_type="user", target_id=str(user.id), details=f"Requested {payload.requested_role} access")
    db.commit()
    db.refresh(user)
    return serialize_user(db, user)


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> AuthResponse:
    normalized_email = payload.email.lower().strip()
    rate_key = _rate_limit_key(request, normalized_email)
    _enforce_login_rate_limit(db, rate_key)

    user = db.scalar(select(User).where(User.email == normalized_email))
    if not user or not verify_password(payload.password, user.password_hash):
        _record_failed_login(db, rate_key)
        record_audit(db, actor_id=user.id if user else None, action="LOGIN_FAILED", target_type="user", target_id=str(user.id) if user else normalized_email, details="Invalid credentials")
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated. Contact an administrator.")
    if user.status == UserStatus.PENDING:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Your account is pending Admin approval.")
    if user.status != UserStatus.ACTIVE:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Account is {user.status.value.lower()}. Contact an administrator.")

    _clear_login_failures(db, rate_key)
    role_names = get_role_names(db, user)
    if payload.require_role_choice and len(role_names) > 1 and not payload.selected_role:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "ROLE_SELECTION_REQUIRED", "roles": role_names},
        )
    if payload.selected_role:
        chosen = payload.selected_role.upper()
        if chosen not in role_names:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not hold the selected role.")
        primary = chosen
    else:
        primary = next((r.role.name for r in user.role_assignments if r.is_primary), (role_names[0] if role_names else None))

    token = create_access_token(
        user_id=str(user.id), email=user.email, name=user.full_name,
        roles=[primary] if payload.selected_role and primary else role_names, primary_role=primary,
        department_id=str(user.department_id) if user.department_id else None,
        status=user.status.value,
    )
    record_audit(db, actor_id=user.id, action="LOGIN_SUCCESS", target_type="user", target_id=str(user.id))
    db.commit()
    return AuthResponse(access_token=token, user=serialize_user(db, user))


@router.post("/set-password")
def set_password_via_link(payload: SetPasswordRequest, db: Session = Depends(get_db)) -> dict:
    normalized_email = payload.email.lower().strip()
    now = datetime.now(timezone.utc)
    token_hash = hash_setup_token(payload.token)
    invalid_link = HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password setup link is invalid or has expired.")
    user = db.scalar(select(User).where(User.email == normalized_email))
    setup_row = None
    if user:
        setup_row = db.scalar(
            select(PasswordSetupToken)
            .where(
                PasswordSetupToken.user_id == user.id,
                PasswordSetupToken.token == token_hash,
                PasswordSetupToken.used_at.is_(None),
            )
            .order_by(PasswordSetupToken.created_at.desc())
        )
    if not setup_row:
        raise invalid_link
    exp = setup_row.expires_at.replace(tzinfo=timezone.utc) if setup_row.expires_at.tzinfo is None else setup_row.expires_at
    if exp < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Password setup link is invalid or has expired.")
    setup_row.used_at = now

    user.password_hash = hash_password(payload.new_password)
    user.is_email_verified = True
    record_audit(db, actor_id=user.id, action="PASSWORD_SET_VIA_LINK", target_type="user", target_id=str(user.id))
    db.commit()
    return {"message": "Password set successfully. You can now sign in."}


@router.get("/me", response_model=UserPublic)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserPublic:
    return serialize_user(db, current_user)


class StudentProfileOut(BaseModel):
    user_id: uuid.UUID
    full_name: str
    email: str
    phone: str | None = None
    college_name: str = "Prakalp Institute of Technology"
    department_id: uuid.UUID | None = None
    department_name: str | None = None
    roll_number: str = ""
    class_name: str | None = None
    semester: str | None = None
    section: str | None = None


class StudentProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=32)
    college_name: str | None = Field(default=None, max_length=160)
    department_id: uuid.UUID | None = None
    roll_number: str | None = Field(default=None, max_length=64)
    class_name: str | None = Field(default=None, max_length=32)
    semester: str | None = Field(default=None, max_length=16)
    section: str | None = Field(default=None, max_length=8)


@router.get("/profile", response_model=StudentProfileOut)
def get_my_profile(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> StudentProfileOut:
    prof = db.scalar(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    dept = db.get(Department, current_user.department_id) if current_user.department_id else None
    return StudentProfileOut(
        user_id=current_user.id,
        full_name=current_user.full_name,
        email=current_user.email,
        phone=current_user.phone,
        college_name=(prof.college_name if prof and prof.college_name else "Prakalp Institute of Technology"),
        department_id=current_user.department_id,
        department_name=dept.name if dept else None,
        roll_number=prof.roll_number if prof else "",
        class_name=prof.class_name if prof else None,
        semester=prof.semester if prof else None,
        section=prof.section if prof else None,
    )


@router.patch("/profile", response_model=StudentProfileOut)
def update_my_profile(payload: StudentProfileUpdateRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> StudentProfileOut:
    prof = db.scalar(select(StudentProfile).where(StudentProfile.user_id == current_user.id))
    immutable_detail = "Department and roll number are locked after the first save; contact a coordinator or admin."

    if payload.department_id is not None:
        if current_user.department_id is not None and payload.department_id != current_user.department_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=immutable_detail)
        if not db.get(Department, payload.department_id):
            raise HTTPException(status_code=404, detail="Department not found.")
        current_user.department_id = payload.department_id
    if payload.roll_number is not None:
        roll = payload.roll_number.strip()
        if prof and prof.roll_number and roll != prof.roll_number:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=immutable_detail)

    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        current_user.phone = payload.phone.strip()

    if not prof:
        prof = StudentProfile(user_id=current_user.id, roll_number=(payload.roll_number or "").strip(), department_id=current_user.department_id)
        db.add(prof)
        db.flush()
    if payload.college_name is not None:
        prof.college_name = payload.college_name.strip()
    if payload.roll_number is not None:
        prof.roll_number = payload.roll_number.strip()
    if payload.department_id is not None:
        prof.department_id = payload.department_id
    if payload.class_name is not None:
        prof.class_name = payload.class_name
    if payload.semester is not None:
        prof.semester = payload.semester
    if payload.section is not None:
        prof.section = payload.section

    record_audit(db, actor_id=current_user.id, action="PROFILE_UPDATED", target_type="user", target_id=str(current_user.id))
    db.commit()
    return get_my_profile(current_user=current_user, db=db)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=128)


@router.post("/change-password")
def change_my_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")
    current_user.password_hash = hash_password(payload.new_password)
    record_audit(db, actor_id=current_user.id, action="PASSWORD_CHANGED", target_type="user", target_id=str(current_user.id))
    db.commit()
    return {"message": "Password updated successfully."}
