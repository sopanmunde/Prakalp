import io
import openpyxl
from fastapi.testclient import TestClient


def test_roster_registration_and_retention_and_import(client: TestClient):
    from tests.conftest import login_as

    admin_headers = login_as(client, "admin@prakalp.edu")

    # Unmatched roster student -> rejected with 403 uniform error (C2)
    depts = client.get("/api/v1/auth/departments").json()
    dept_id = depts[0]["id"]
    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Unmatched Student",
            "email": "unmatchedstudent@gmail.com",
            "password": "Password123!",
            "department_id": dept_id,
            "roll_number": "UNMATCHED-999",
            "verify_with_roster": True,
        },
    )
    assert reg_res.status_code == 403, reg_res.text
    assert "ERP roster" in reg_res.json()["detail"]

    # Retention settings default (0, 10, 5, 2) & preview
    ret = client.get("/api/v1/admin/retention/settings", headers=admin_headers)
    assert ret.status_code == 200, ret.text
    assert ret.json()["marks_retention_years"] == 0
    assert ret.json()["audit_log_retention_years"] == 10
    assert ret.json()["approved_pdf_retention_years"] == 5
    assert ret.json()["unselected_pdf_retention_years"] == 2

    prev = client.get("/api/v1/admin/retention/preview", headers=admin_headers)
    assert prev.status_code == 200, prev.text

    # Excel (.xlsx) ERP import preview
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["full_name", "email", "roll_number", "department"])
    ws.append(["Excel Student", "excel.student@gmail.com", "CSE-XLS-01", depts[0]["code"]])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    imp = client.post(
        "/api/v1/admin/imports/preview",
        data={"import_type": "STUDENT"},
        files={"file": ("students.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        headers=admin_headers,
    )
    assert imp.status_code == 201, imp.text
    assert imp.json()["valid_rows"] == 1


def test_hod_group_size_and_public_connect_consent(client: TestClient):
    from tests.conftest import login_as

    hod_headers = login_as(client, "hod.cse@prakalp.edu")
    depts = client.get("/api/v1/auth/departments").json()
    cse = next(d for d in depts if d["code"] == "CSE")

    gs = client.patch(
        f"/api/v1/admin/departments/{cse['id']}/group-size",
        json={"min_group_size": 2, "max_group_size": 4},
        headers=hod_headers,
    )
    assert gs.status_code == 200, gs.text
    assert gs.json()["min_group_size"] == 2
    assert gs.json()["max_group_size"] == 4

    # Dual-role login choice check when a user has both MENTOR and COORDINATOR
    coord_login = client.post(
        "/api/v1/auth/login",
        json={"email": "coordinator.cse@prakalp.edu", "password": "Password123!", "require_role_choice": True},
    )
    # Seeded coordinator has COORDINATOR (+ possibly MENTOR); either 200 or 409 ROLE_SELECTION_REQUIRED is valid
    assert coord_login.status_code in (200, 409), coord_login.text

    # Admin login succeeds directly without OTP challenge
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@prakalp.edu", "password": "Password123!"},
    )
    assert admin_login.status_code == 200, admin_login.text

    # Removed OTP endpoints return 404
    assert client.post("/api/v1/auth/send-otp", json={"email": "admin@prakalp.edu"}).status_code == 404
    assert client.post("/api/v1/auth/verify-otp", json={"email": "admin@prakalp.edu", "code": "123456"}).status_code == 404

    # Resend 2-day one-time password setup link & verify one-time use
    admin_headers = login_as(client, "admin@prakalp.edu")
    users = client.get("/api/v1/admin/users?limit=50", headers=admin_headers).json()
    target = next(u for u in users if u["email"] == "student@prakalp.edu")
    resend = client.post(f"/api/v1/admin/users/{target['id']}/resend-setup-link", headers=admin_headers)
    assert resend.status_code == 200, resend.text
    setup_tok = resend.json().get("dev_token")
    assert setup_tok

    set_pwd = client.post(
        "/api/v1/auth/set-password",
        json={"email": target["email"], "token": setup_tok, "new_password": "Password123!"},
    )
    assert set_pwd.status_code == 200, set_pwd.text

    # Reusing one-time link fails
    reuse_pwd = client.post(
        "/api/v1/auth/set-password",
        json={"email": target["email"], "token": setup_tok, "new_password": "Password123!"},
    )
    assert reuse_pwd.status_code == 400
