"""Tests for authentication, pending approvals, privilege escalation prevention, and RBAC."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import login_as


def test_student_registration_requires_roster_match(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "new.student@prakalp.edu",
            "password": "StrongPassword123!",
            "full_name": "Meera Nair",
            "roll_number": "CSE-2026-099",
            "phone": "+919876543210",
        },
    )
    assert response.status_code == 403, response.text
    assert "ERP roster" in response.json()["detail"]


def test_roster_bypass_is_rejected(client: TestClient) -> None:
    depts = client.get("/api/v1/auth/departments").json()
    cse = next(dept for dept in depts if dept["code"] == "CSE")
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "bypass.student@prakalp.edu",
            "password": "StrongPassword123!",
            "full_name": "Rahul Verma",
            "roll_number": "CSE-2026-098",
            "department_id": cse["id"],
            "verify_with_roster": False,
        },
    )
    assert response.status_code == 403, response.text
    assert "ERP roster" in response.json()["detail"]


def test_public_departments_and_registration_with_department(client: TestClient) -> None:
    departments_resp = client.get("/api/v1/auth/departments")
    assert departments_resp.status_code == 200
    departments = departments_resp.json()
    cse = next(dept for dept in departments if dept["code"] == "CSE")

    # Unmatched roll in CSE is rejected with the uniform generic message
    unmatched = client.post(
        "/api/v1/auth/register",
        json={
            "email": "dept.student@prakalp.edu",
            "password": "StrongPassword123!",
            "full_name": "Dept Student",
            "roll_number": "CSE-2026-100",
            "department_id": cse["id"],
        },
    )
    assert unmatched.status_code == 403, unmatched.text

    # Seeded roster roll in CSE (CSE-2026-014) matches ERP roster and succeeds
    matched = client.post(
        "/api/v1/auth/register",
        json={
            "email": "matched.roster@prakalp.edu",
            "password": "StrongPassword123!",
            "full_name": "Matched Roster Student",
            "roll_number": "CSE-2026-014",
            "department_id": cse["id"],
        },
    )
    assert matched.status_code == 201, matched.text
    assert matched.json()["user"]["status"] == "ACTIVE"
    assert matched.json()["user"]["department_id"] == cse["id"]


def test_public_request_access_blocks_admin_and_marks_faculty_pending(client: TestClient) -> None:
    blocked_admin = client.post(
        "/api/v1/auth/request-access",
        json={
            "email": "attacker@prakalp.edu",
            "password": "StrongPassword123!",
            "full_name": "Not Admin",
            "requested_role": "ADMIN",
        },
    )
    assert blocked_admin.status_code in (403, 422)

    pending_resp = client.post(
        "/api/v1/auth/request-access",
        json={
            "email": "applicant.mentor@prakalp.edu",
            "password": "StrongPassword123!",
            "full_name": "Dr. Kavita Rao",
            "requested_role": "MENTOR",
        },
    )
    assert pending_resp.status_code == 201
    user_id = pending_resp.json()["id"]
    assert pending_resp.json()["status"] == "PENDING"

    denied_login = client.post(
        "/api/v1/auth/login",
        json={"email": "applicant.mentor@prakalp.edu", "password": "StrongPassword123!"},
    )
    assert denied_login.status_code == 403

    admin_headers = login_as(client, "admin@prakalp.edu")
    approve = client.patch(
        f"/api/v1/admin/users/{user_id}",
        headers=admin_headers,
        json={"status": "ACTIVE"},
    )
    assert approve.status_code == 200
    assert approve.json()["status"] == "ACTIVE"

    allowed_login = client.post(
        "/api/v1/auth/login",
        json={"email": "applicant.mentor@prakalp.edu", "password": "StrongPassword123!"},
    )
    assert allowed_login.status_code == 200
    assert "MENTOR" in allowed_login.json()["user"]["roles"]


def test_rbac_role_matrix_on_admin_endpoints(client: TestClient) -> None:
    student_headers = login_as(client, "student@prakalp.edu")
    faculty_headers = login_as(client, "faculty@prakalp.edu")
    principal_headers = login_as(client, "principal@prakalp.edu")
    admin_headers = login_as(client, "admin@prakalp.edu")

    assert client.get("/api/v1/admin/users").status_code == 401
    assert client.get("/api/v1/admin/users", headers=student_headers).status_code == 403
    assert client.get("/api/v1/admin/users", headers=faculty_headers).status_code == 403
    assert client.get("/api/v1/admin/users", headers=principal_headers).status_code == 403
    assert client.get("/api/v1/admin/users", headers=admin_headers).status_code == 200

    payload = {
        "email": "new.principal@prakalp.edu",
        "password": "StrongPassword123!",
        "full_name": "Dr. Suresh Verma",
        "role": "PRINCIPAL",
    }
    assert client.post("/api/v1/admin/users", headers=principal_headers, json=payload).status_code == 403
    # Only one active Principal is allowed at a time -> 409 while seeded Principal is active
    assert client.post("/api/v1/admin/users", headers=admin_headers, json=payload).status_code == 409

    # Disable current Principal, then creating the new Principal succeeds
    current_prin = next(
        u for u in client.get("/api/v1/admin/users", headers=admin_headers).json()
        if "PRINCIPAL" in u["roles"]
    )
    assert client.patch(f"/api/v1/admin/users/{current_prin['id']}", headers=admin_headers, json={"status": "SUSPENDED"}).status_code == 200
    created = client.post("/api/v1/admin/users", headers=admin_headers, json=payload)
    assert created.status_code == 201
    assert "PRINCIPAL" in created.json()["roles"]


def test_tampered_jwt_is_rejected(client: TestClient) -> None:
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer invalid.jwt.token"},
    )
    assert response.status_code == 401


def test_settings_public_returns_only_four_fields_for_student(client: TestClient) -> None:
    student_headers = login_as(client, "student@prakalp.edu")

    response = client.get("/api/v1/admin/settings/public", headers=student_headers)
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body.keys()) == {"min_proposals", "max_proposals", "max_pdf_size_kb", "edit_window_hours"}
    assert body["min_proposals"] == 3
    assert body["max_proposals"] == 3
    assert body["max_pdf_size_kb"] == 200
    assert body["edit_window_hours"] == 48


def test_settings_public_anonymous_gets_401(client: TestClient) -> None:
    assert client.get("/api/v1/admin/settings/public").status_code == 401


def test_student_cannot_read_admin_settings(client: TestClient) -> None:
    student_headers = login_as(client, "student@prakalp.edu")
    assert client.get("/api/v1/admin/settings", headers=student_headers).status_code == 403


def test_hod_cannot_read_admin_settings(client: TestClient) -> None:
    hod_headers = login_as(client, "hod.cse@prakalp.edu")
    assert client.get("/api/v1/admin/settings", headers=hod_headers).status_code == 403


def test_c3_settings_permissions_admin_vs_coordinator(client: TestClient) -> None:
    admin = login_as(client, "admin@prakalp.edu")
    coord = login_as(client, "coordinator.cse@prakalp.edu")
    hod = login_as(client, "hod.cse@prakalp.edu")
    mentor = login_as(client, "faculty@prakalp.edu")
    student = login_as(client, "student@prakalp.edu")

    # Admin updates any workspace setting
    upd_admin = client.patch(
        "/api/v1/admin/settings",
        headers=admin,
        json={"college_name": "Prakalp Test Institute", "edit_window_hours": 72},
    )
    assert upd_admin.status_code == 200, upd_admin.text
    assert upd_admin.json()["college_name"] == "Prakalp Test Institute"
    assert upd_admin.json()["edit_window_hours"] == 72

    # Coordinator may update ONLY edit_window_hours
    upd_coord_ok = client.patch(
        "/api/v1/admin/settings",
        headers=coord,
        json={"edit_window_hours": 36},
    )
    assert upd_coord_ok.status_code == 200, upd_coord_ok.text
    assert upd_coord_ok.json()["edit_window_hours"] == 36

    # Coordinator rejected on institutional settings and retention endpoints
    assert client.patch("/api/v1/admin/settings", headers=coord, json={"college_name": "Hijacked"}).status_code == 403
    assert client.patch("/api/v1/admin/settings", headers=coord, json={"min_proposals": 1}).status_code == 403
    assert client.patch("/api/v1/admin/settings", headers=coord, json={"max_pdf_size_kb": 150}).status_code == 403
    assert client.get("/api/v1/admin/retention/settings", headers=coord).status_code == 403
    assert client.get("/api/v1/admin/retention/preview", headers=coord).status_code == 403

    # Other roles cannot change settings
    for hdr in (hod, mentor, student):
        assert client.patch("/api/v1/admin/settings", headers=hdr, json={"edit_window_hours": 24}).status_code == 403
