"""Regression tests for approved audit findings (see AUDIT_REPORT.md)."""

from __future__ import annotations

import uuid

import bcrypt
from fastapi.testclient import TestClient

from app.security import hash_password
from tests.conftest import login_as


def test_audit_12_test_config_uses_low_bcrypt_rounds() -> None:
    """Test environment must not pay production bcrypt cost on every seed."""
    hashed = hash_password("rounds-check-password")
    rounds = int(hashed.split("$")[2])
    assert rounds <= 6, f"expected low bcrypt rounds in test config, got {rounds}"


def test_audit_01_registration_requires_roster_match_by_default(client: TestClient) -> None:
    """An outsider not on the ERP roster must not receive an ACTIVE student account."""
    depts = client.get("/api/v1/auth/departments").json()
    cse = next(d for d in depts if d["code"] == "CSE")
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "outsider.audit@prakalp.edu",
            "password": "StrongPassword123!",
            "full_name": "Outside Applicant",
            "department_id": cse["id"],
            "roll_number": "OUTSIDER-001",
        },
    )
    assert reg.status_code == 201, reg.text
    assert reg.json()["user"]["status"] == "PENDING"
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "outsider.audit@prakalp.edu", "password": "StrongPassword123!"},
    )
    assert login.status_code == 403


def test_audit_01_directory_endpoints_enforce_role_and_department_scope(client: TestClient) -> None:
    """Allowed roles see only their own department; forbidden roles get 403."""
    depts = client.get("/api/v1/auth/departments").json()
    cse = next(d for d in depts if d["code"] == "CSE")
    ece = next(d for d in depts if d["code"] == "ECE")

    student = login_as(client, "student@prakalp.edu")
    principal = login_as(client, "principal@prakalp.edu")
    faculty = login_as(client, "faculty@prakalp.edu")
    coord = login_as(client, "coordinator.cse@prakalp.edu")
    admin = login_as(client, "admin@prakalp.edu")

    for path in ("/api/v1/groups/eligible-students", "/api/v1/groups/faculty-guides"):
        assert client.get(path, headers=principal).status_code == 403
        assert client.get(path, headers=faculty).status_code == 403
        assert client.get(path, headers=coord).status_code == 200
        assert client.get(path, headers=admin).status_code == 200
        assert client.get(path, headers=student).status_code == 200
        assert client.get(f"{path}?department_id={ece['id']}", headers=student).status_code == 403
        assert client.get(f"{path}?department_id={cse['id']}", headers=student).status_code == 200

    student_guides = client.get("/api/v1/groups/faculty-guides", headers=student).json()
    assert {g["department_id"] for g in student_guides} <= {cse["id"]}
    assert all(g["email"] != "faculty3@prakalp.edu" for g in student_guides)

    all_students = client.get("/api/v1/groups/eligible-students", headers=admin).json()
    assert any(s["email"] == "student4@prakalp.edu" for s in all_students)
    assert uuid.UUID(cse["id"]) is not None


def test_audit_02_setup_token_is_hashed_at_rest(client: TestClient, db_session) -> None:
    """Plaintext one-time setup token must never be stored in the database."""
    from sqlalchemy import select

    from app.models import PasswordSetupToken

    admin = login_as(client, "admin@prakalp.edu")
    users = client.get("/api/v1/admin/users?limit=50", headers=admin).json()
    target = next(u for u in users if u["email"] == "student2@prakalp.edu")
    resend = client.post(f"/api/v1/admin/users/{target['id']}/resend-setup-link", headers=admin)
    assert resend.status_code == 200, resend.text
    raw_token = resend.json().get("dev_token")
    assert raw_token

    row = db_session.scalar(
        select(PasswordSetupToken)
        .where(PasswordSetupToken.user_id == uuid.UUID(target["id"]))
        .order_by(PasswordSetupToken.created_at.desc())
    )
    assert row is not None
    assert row.token != raw_token
    assert row.expires_at is not None

    # The raw token still works once (hash comparison on lookup).
    claimed = client.post(
        "/api/v1/auth/set-password",
        json={"email": target["email"], "token": raw_token, "new_password": "NewStrongPassword123!"},
    )
    assert claimed.status_code == 200, claimed.text


def test_audit_02_email_fallback_does_not_log_body(client: TestClient, caplog, monkeypatch) -> None:
    """Fallback email logging must not print message bodies or one-time tokens."""
    from app.email_service import send_email_notification

    monkeypatch.delenv("SMTP_HOST", raising=False)
    secret = "ONE-TIME-SECRET-TOKEN-987654"
    with caplog.at_level("INFO", logger="prakalp.email"):
        sent = send_email_notification("someone@prakalp.edu", "Account setup", f"Link: {secret}")
    assert sent is False
    assert secret not in caplog.text


def test_audit_02_set_password_does_not_enumerate_accounts(client: TestClient) -> None:
    """Unknown email and invalid token must produce the same response."""
    unknown = client.post(
        "/api/v1/auth/set-password",
        json={"email": "no.such.account@prakalp.edu", "token": "invalid-token", "new_password": "NewStrongPassword123!"},
    )
    wrong_token = client.post(
        "/api/v1/auth/set-password",
        json={"email": "student@prakalp.edu", "token": "invalid-token", "new_password": "NewStrongPassword123!"},
    )
    assert unknown.status_code == wrong_token.status_code
    assert unknown.json() == wrong_token.json()


def test_audit_03_dev_mode_rejects_non_local_database(monkeypatch) -> None:
    """Development mode must not be usable against a shared remote database."""
    from pydantic import ValidationError

    from app.config import Settings

    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user:pass@remote.example.com:5432/prakalp")
    monkeypatch.setenv("JWT_SECRET", "test-secret-minimum-32-characters-long-123")
    monkeypatch.setenv("AUTO_INIT_DB", "false")
    monkeypatch.setenv("AUTO_SEED_DEMO", "false")
    with __import__("pytest").raises((ValueError, ValidationError)):
        Settings(_env_file=None)


def test_audit_03_production_requires_strong_secret_and_disables_auto_flags(monkeypatch) -> None:
    from pydantic import ValidationError

    from app.config import Settings

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://user:pass@remote.example.com:5432/prakalp")
    monkeypatch.delenv("JWT_SECRET", raising=False)
    monkeypatch.delenv("AUTO_INIT_DB", raising=False)
    monkeypatch.delenv("AUTO_SEED_DEMO", raising=False)
    with __import__("pytest").raises((ValueError, ValidationError)):
        Settings(_env_file=None)

    monkeypatch.setenv("JWT_SECRET", "a-strong-random-secret-that-is-32-chars-min")
    settings = Settings(_env_file=None)
    assert settings.auto_init_db is False
    assert settings.auto_seed_demo is False


def test_audit_03_deployment_config_has_no_weak_defaults() -> None:
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    compose = (root / "docker-compose.yml").read_text(encoding="utf-8")
    wrangler = (root / "backend" / "wrangler.jsonc").read_text(encoding="utf-8")
    example = (root / ".env.example").read_text(encoding="utf-8")

    assert "JWT_SECRET: ${JWT_SECRET:-dev-only" not in compose
    assert "AUTO_SEED_DEMO: \"true\"" not in compose
    assert "REPLACE_WITH_VERCEL_DOMAIN" not in wrangler
    assert "replace-with-a-32-plus-char-random-secret" not in example


def test_audit_04_login_rate_limit_cannot_be_bypassed_by_spoofed_xff(client: TestClient, db_session) -> None:
    """Rotating X-Forwarded-For must not reset failed-login counts for the same account."""
    from sqlalchemy import select

    from app.models import LoginRateLimit

    statuses = []
    for i in range(12):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": "bruteforce.audit@prakalp.edu", "password": "WrongPassword123!"},
            headers={"X-Forwarded-For": f"203.0.113.{i + 1}"},
        )
        statuses.append(res.status_code)
    assert 429 in statuses, statuses

    row = db_session.scalar(select(LoginRateLimit).where(LoginRateLimit.rate_key.like("%bruteforce.audit@prakalp.edu")))
    assert row is not None
    assert row.locked_until is not None


def test_audit_05_profile_locks_department_and_roll_after_first_save(client: TestClient) -> None:
    """A student must not self-change department or roll number once set."""
    depts = client.get("/api/v1/auth/departments").json()
    cse = next(d for d in depts if d["code"] == "CSE")
    ece = next(d for d in depts if d["code"] == "ECE")
    student = login_as(client, "student@prakalp.edu")

    forbidden = client.patch(
        "/api/v1/auth/profile",
        headers=student,
        json={"department_id": ece["id"], "roll_number": "AUDIT-999"},
    )
    assert forbidden.status_code == 403, forbidden.text

    allowed = client.patch("/api/v1/auth/profile", headers=student, json={"phone": "+919999999999"})
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["department_id"] == cse["id"]
    assert allowed.json()["roll_number"] == "CSE-2026-014"

    # A newly registered user with no department/roll can save them exactly once.
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "profile.first.save@prakalp.edu",
            "password": "StrongPassword123!",
            "full_name": "First Save Student",
            "verify_with_roster": False,
        },
    )
    assert reg.status_code == 201, reg.text
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    first = client.patch(
        "/api/v1/auth/profile",
        headers=headers,
        json={"department_id": cse["id"], "roll_number": "CSE-2026-777"},
    )
    assert first.status_code == 200, first.text
    second = client.patch(
        "/api/v1/auth/profile",
        headers=headers,
        json={"department_id": ece["id"], "roll_number": "ECE-2026-777"},
    )
    assert second.status_code == 403


def test_audit_06_retention_defaults_to_dry_run_and_requires_token(client: TestClient) -> None:
    admin = login_as(client, "admin@prakalp.edu")
    dry = client.post("/api/v1/admin/retention/execute", headers=admin, json={})
    assert dry.status_code == 200, dry.text
    assert dry.json()["dry_run"] is True
    assert dry.json()["confirmation_token"]

    execute_without_token = client.post(
        "/api/v1/admin/retention/execute",
        headers=admin,
        json={"dry_run": False},
    )
    assert execute_without_token.status_code == 400


def test_audit_06_retention_archives_audits_and_deletes_confirmed_file(client: TestClient, db_session, tmp_path, monkeypatch) -> None:
    """Confirmed cleanup archives audit rows and unlinks only stored PDF files."""
    from datetime import datetime, timedelta, timezone

    from sqlalchemy import select

    from app.models import AuditLog, Project
    from app.routers import admin as admin_router

    admin = login_as(client, "admin@prakalp.edu")
    monkeypatch.setattr(admin_router, "UPLOAD_ROOT", tmp_path)

    pdf = tmp_path / "retention-test.pdf"
    pdf.write_bytes(b"%PDF-1.4\nretention test\n")
    proj = db_session.scalar(select(Project).order_by(Project.id))
    assert proj is not None
    proj.pdf_file_path = str(pdf)
    now = datetime.now(timezone.utc)
    proj.pdf_uploaded_at = now - timedelta(days=365 * 6)
    old_log = AuditLog(
        actor_id=None,
        action="OLD_AUDIT_ENTRY",
        target_type="retention_test",
        target_id="audit-06",
        created_at=now - timedelta(days=365 * 11),
    )
    db_session.add(old_log)
    db_session.commit()
    old_log_id = old_log.id

    dry = client.post("/api/v1/admin/retention/execute", headers=admin, json={})
    assert dry.status_code == 200, dry.text
    token = dry.json()["confirmation_token"]
    assert token
    # Dry run must not modify the DB or the file.
    assert pdf.exists()
    assert db_session.get(AuditLog, old_log_id).archived is False

    executed = client.post(
        "/api/v1/admin/retention/execute",
        headers=admin,
        json={"dry_run": False, "confirmation_token": token},
    )
    assert executed.status_code == 200, executed.text
    body = executed.json()
    assert body["dry_run"] is False
    assert body["deleted_audits"] == 0
    assert body["archived_audits"] >= 1
    assert body["deleted_files"] >= 1
    assert not pdf.exists()
    archived = db_session.get(AuditLog, old_log_id)
    assert archived is not None and archived.archived is True


def test_audit_07_ai_action_requires_auth_and_caps_input() -> None:
    """AI server action must require a session, bound input, and check its output."""
    from pathlib import Path

    source = (Path(__file__).resolve().parents[2] / "frontend" / "ai" / "flows" / "plagiarism-check-and-abstract-improver.ts").read_text(encoding="utf-8")
    assert "auth()" in source
    assert ".max(" in source
    assert "return output!" not in source


def test_audit_08_proxy_validates_path_segments() -> None:
    """Proxy must reject traversal/encoded segments and assert normalized /api/v1 target."""
    from pathlib import Path

    source = (Path(__file__).resolve().parents[2] / "frontend" / "app" / "api" / "backend" / "[...path]" / "route.ts").read_text(encoding="utf-8")
    assert 'segment === ".."' in source
    assert "targetUrl.pathname" in source


def test_audit_09_backend_sets_security_headers(client: TestClient) -> None:
    res = client.get("/api/v1/auth/departments")
    assert res.status_code == 200
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert "max-age=" in res.headers.get("strict-transport-security", "")
    assert "default-src" in res.headers.get("content-security-policy-report-only", "")
    assert res.headers.get("referrer-policy")


def test_audit_09_next_config_sets_security_headers() -> None:
    from pathlib import Path

    source = (Path(__file__).resolve().parents[2] / "frontend" / "next.config.ts").read_text(encoding="utf-8")
    for header in (
        "Strict-Transport-Security",
        "X-Content-Type-Options",
        "X-Frame-Options",
        "Content-Security-Policy-Report-Only",
        "Referrer-Policy",
    ):
        assert header in source


def test_audit_10_unassigned_students_registered_once_with_access_control(client: TestClient) -> None:
    """Only one /unassigned-students route exists and it enforces roles."""
    from app.routers.groups import router

    matches = [
        route for route in router.routes
        if getattr(route, "path", "") == "/groups/unassigned-students"
    ]
    assert len(matches) == 1

    student = login_as(client, "student@prakalp.edu")
    coordinator = login_as(client, "coordinator.cse@prakalp.edu")
    principal = login_as(client, "principal@prakalp.edu")
    admin = login_as(client, "admin@prakalp.edu")

    assert client.get("/api/v1/groups/unassigned-students", headers=student).status_code == 403
    assert client.get("/api/v1/groups/unassigned-students", headers=principal).status_code == 403
    assert client.get("/api/v1/groups/unassigned-students", headers=coordinator).status_code == 200
    assert client.get("/api/v1/groups/unassigned-students", headers=admin).status_code == 200


def test_audit_11_principal_limited_to_final_figures(client: TestClient) -> None:
    """Principal sees final figures, but not user PII lists or audit logs."""
    principal = login_as(client, "principal@prakalp.edu")
    admin = login_as(client, "admin@prakalp.edu")
    student = login_as(client, "student@prakalp.edu")

    for path in ("/api/v1/admin/users", "/api/v1/admin/audit-logs"):
        assert client.get(path, headers=admin).status_code == 200
        assert client.get(path, headers=principal).status_code == 403
        assert client.get(path, headers=student).status_code == 403

    assert client.get("/api/v1/workspace/analytics", headers=principal).status_code == 200


def test_audit_11_docs_match_seed_accounts_and_password_warning() -> None:
    """README and start.ps1 must document real seed logins and dev-only password."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    readme = (root / "README.md").read_text(encoding="utf-8")
    start = (root / "start.ps1").read_text(encoding="utf-8")

    assert "faculty@prakalp.edu" in readme
    assert "faculty@prakalp.edu" in start
    assert "mentor@prakalp.edu" not in readme
    assert "mentor@prakalp.edu" not in start
    assert "development" in readme.lower() and "Password123!" in readme
    assert "development" in start.lower() and "Password123!" in start
