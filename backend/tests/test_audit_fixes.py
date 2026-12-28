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
