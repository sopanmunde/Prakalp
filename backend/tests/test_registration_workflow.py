"""End-to-end tests for project registration, cross-dept membership, PDFs, visibility, deadlines, and approval workflow."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from tests.conftest import login_as

VALID_PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n"


def test_cross_dept_membership_and_cycle_locking(client: TestClient) -> None:
    admin = login_as(client, "admin@prakalp.edu")
    depts = client.get("/api/v1/admin/departments", headers=admin).json()
    cse_id = next(d["id"] for d in depts if d["code"] == "CSE")

    # Provision 2 fresh students in CSE and use seeded student3 (ECE) & student4 (MECH)
    s1 = client.post("/api/v1/admin/users", headers=admin, json={
        "email": "reg1@prakalp.edu",
        "password": "StrongPassword123!",
        "full_name": "Cross Leader",
        "role": "STUDENT",
        "status": "ACTIVE",
        "roll_number": "CSE-2026-901",
        "department_id": cse_id,
    })
    assert s1.status_code == 201, s1.text
    s1_headers = login_as(client, "reg1@prakalp.edu", "StrongPassword123!")

    s2 = client.post("/api/v1/admin/users", headers=admin, json={
        "email": "reg2@prakalp.edu",
        "password": "StrongPassword123!",
        "full_name": "Other Leader",
        "role": "STUDENT",
        "status": "ACTIVE",
        "roll_number": "CSE-2026-902",
        "department_id": cse_id,
    })
    assert s2.status_code == 201, s2.text
    s2_headers = login_as(client, "reg2@prakalp.edu", "StrongPassword123!")

    # s1 creates group
    grp = client.post("/api/v1/groups", headers=s1_headers, json={"name": "Cross Dept Innovators", "max_members": 4})
    assert grp.status_code == 201, grp.text
    g1_id = grp.json()["id"]

    # s1 adds ECE student3 (cross-department!); directory discovery needs global scope
    eligible = client.get("/api/v1/groups/eligible-students", headers=admin).json()
    ece_stu = next(e for e in eligible if e["email"] == "student3@prakalp.edu" or e["email"] == "student4@prakalp.edu")
    added = client.post(f"/api/v1/groups/{g1_id}/members", headers=s1_headers, json={"user_id": ece_stu["user_id"]})
    assert added.status_code == 201, added.text
    member_id = next(m["id"] for m in added.json()["members"] if m["user_id"] == ece_stu["user_id"])

    # s2 creates another group and tries to add the same student -> 409 Conflict
    grp2 = client.post("/api/v1/groups", headers=s2_headers, json={"name": "Second Group", "max_members": 4})
    assert grp2.status_code == 201, grp2.text
    g2_id = grp2.json()["id"]
    conflict = client.post(f"/api/v1/groups/{g2_id}/members", headers=s2_headers, json={"user_id": ece_stu["user_id"]})
    assert conflict.status_code == 409

    # s1 removes member -> reservation released -> s2 can now add them
    removed = client.delete(f"/api/v1/groups/{g1_id}/members/{member_id}", headers=s1_headers)
    assert removed.status_code == 200, removed.text
    added2 = client.post(f"/api/v1/groups/{g2_id}/members", headers=s2_headers, json={"user_id": ece_stu["user_id"]})
    assert added2.status_code == 201, added2.text


def test_proposals_pdfs_visibility_deadlines_and_approval_flow(client: TestClient) -> None:
    admin = login_as(client, "admin@prakalp.edu")
    coord = login_as(client, "coordinator.cse@prakalp.edu")
    hod = login_as(client, "hod.cse@prakalp.edu")
    faculty = login_as(client, "faculty@prakalp.edu")

    depts = client.get("/api/v1/admin/departments", headers=admin).json()
    cse_id = next(d["id"] for d in depts if d["code"] == "CSE")

    reg = client.post("/api/v1/admin/users", headers=admin, json={
        "email": "workflow.stu@prakalp.edu",
        "password": "StrongPassword123!",
        "full_name": "Workflow Student",
        "role": "STUDENT",
        "status": "ACTIVE",
        "roll_number": "CSE-2026-910",
        "department_id": cse_id,
    })
    assert reg.status_code == 201, reg.text
    stu_headers = login_as(client, "workflow.stu@prakalp.edu", "StrongPassword123!")
    other_stu_headers = login_as(client, "student2@prakalp.edu")

    grp = client.post("/api/v1/groups", headers=stu_headers, json={"name": "Workflow Titans", "class_name": "Final Year", "semester": "8", "section": "A"})
    assert grp.status_code == 201, grp.text
    group_id = grp.json()["id"]

    # Create 3 proposals (1st Private, 2nd Public, 3rd Private)
    prop_ids: list[str] = []
    for idx in range(1, 4):
        vis = "PUBLIC" if idx == 2 else "PRIVATE"
        p = client.post("/api/v1/projects", headers=stu_headers, json={
            "group_id": group_id,
            "title": f"Autonomous Campus Proposal {idx}",
            "abstract": "Detailed capstone abstract covering problem statement, methodology, architecture, and expected outcomes.",
            "domain": "AI Systems",
            "preference_order": idx,
            "visibility": vis,
        })
        assert p.status_code == 201, p.text
        prop_ids.append(p.json()["id"])

    # Reject invalid non-PDF upload & oversized PDF
    bad_pdf = client.post(f"/api/v1/projects/{prop_ids[0]}/pdf", headers=stu_headers, files={"file": ("notes.txt", b"not a pdf", "text/plain")})
    assert bad_pdf.status_code == 400

    big_pdf = client.post(f"/api/v1/projects/{prop_ids[0]}/pdf", headers=stu_headers, files={"file": ("big.pdf", b"%PDF-1.4\n" + b"0" * (210 * 1024), "application/pdf")})
    assert big_pdf.status_code == 413

    # Submission fails before PDFs and guide preferences
    assert client.post(f"/api/v1/groups/{group_id}/submit", headers=stu_headers).status_code == 400

    # Upload valid PDFs to all 3 proposals
    for pid in prop_ids:
        up = client.post(f"/api/v1/projects/{pid}/pdf", headers=stu_headers, files={"file": ("proposal.pdf", VALID_PDF, "application/pdf")})
        assert up.status_code == 200, up.text
        assert up.json()["pdf_file_name"] == "proposal.pdf"

    # Private proposal #1 blocked for unrelated student; Public proposal #2 readable but not editable
    assert client.get(f"/api/v1/projects/{prop_ids[0]}", headers=other_stu_headers).status_code == 403
    assert client.get(f"/api/v1/projects/{prop_ids[0]}/pdf", headers=other_stu_headers).status_code == 403
    assert client.get(f"/api/v1/projects/{prop_ids[1]}", headers=other_stu_headers).status_code == 200
    assert client.get(f"/api/v1/projects/{prop_ids[1]}/pdf", headers=other_stu_headers).status_code == 200
    assert client.patch(f"/api/v1/projects/{prop_ids[1]}", headers=other_stu_headers, json={"title": "Hijack Attempt"}).status_code == 403

    # Save 3 distinct guide preferences (global directory for cross-dept faculty)
    guides = client.get("/api/v1/groups/faculty-guides", headers=admin).json()
    assert len(guides) >= 3
    # Reject duplicate preference
    assert client.put(f"/api/v1/groups/{group_id}/guide-preferences", headers=stu_headers, json={"faculty_ids": [guides[0]["id"], guides[0]["id"], guides[1]["id"]]}).status_code == 400
    prefs = client.put(f"/api/v1/groups/{group_id}/guide-preferences", headers=stu_headers, json={"faculty_ids": [guides[0]["id"], guides[1]["id"], guides[2]["id"]]}).json()
    assert len(prefs["guide_preferences"]) == 3

    # Final submit
    submitted = client.post(f"/api/v1/groups/{group_id}/submit", headers=stu_headers)
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["workflow_stage"] == "Submitted"
    assert submitted.json()["edit_deadline"] is not None

    # Expire deadline via Coordinator -> student edit rejected -> Coordinator reopens -> student edit succeeds
    past = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    assert client.patch(f"/api/v1/groups/{group_id}/deadline", headers=coord, json={"edit_deadline": past, "reopen": False, "reason": "Testing expired window"}).status_code == 200
    assert client.patch(f"/api/v1/projects/{prop_ids[0]}", headers=stu_headers, json={"title": "After Deadline Edit"}).status_code == 403

    future = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat()
    assert client.patch(f"/api/v1/groups/{group_id}/deadline", headers=coord, json={"edit_deadline": future, "reopen": True, "reason": "Allowing student revision"}).status_code == 200
    assert client.patch(f"/api/v1/projects/{prop_ids[0]}", headers=stu_headers, json={"title": "Updated Before Reopened Deadline"}).status_code == 200

    # Admin cannot select proposal, assign guide, or record HOD decision
    assert client.post(f"/api/v1/groups/{group_id}/select-proposal", headers=admin, json={"proposal_id": prop_ids[0]}).status_code == 403
    assert client.post(f"/api/v1/groups/{group_id}/hod-decision", headers=admin, json={"decision": "APPROVED"}).status_code == 403

    # Coordinator selects proposal #1 and assigns guide
    sel = client.post(f"/api/v1/groups/{group_id}/select-proposal", headers=coord, json={"proposal_id": prop_ids[0], "comment": "Best fit"})
    assert sel.status_code == 200, sel.text
    assert sel.json()["selected_proposal_id"] == prop_ids[0]

    fac1 = next(g["id"] for g in guides if g["email"] == "faculty@prakalp.edu")
    fac2 = next(g["id"] for g in guides if g["email"] == "faculty2@prakalp.edu")
    assert client.post(f"/api/v1/groups/{group_id}/guide", headers=coord, json={"faculty_id": fac1, "reason": "Initial guide allocation"}).status_code == 200
    # Reassigning to fac2 without reason fails; with reason succeeds; then reassign back to fac1
    assert client.post(f"/api/v1/groups/{group_id}/guide", headers=coord, json={"faculty_id": fac2}).status_code == 400
    assert client.post(f"/api/v1/groups/{group_id}/guide", headers=coord, json={"faculty_id": fac2, "reason": "Workload balancing"}).status_code == 200
    assert client.post(f"/api/v1/groups/{group_id}/guide", headers=coord, json={"faculty_id": fac1, "reason": "Domain match"}).status_code == 200

    # Faculty guide recommends -> HOD approves
    rev = client.post(f"/api/v1/projects/{prop_ids[0]}/review", headers=faculty, json={"status": "HOD_REVIEW", "review_notes": "Solid proposal"})
    assert rev.status_code == 200, rev.text
    assert client.post(f"/api/v1/groups/{group_id}/hod-decision", headers=hod, json={"decision": "REJECTED"}).status_code == 400
    approved = client.post(f"/api/v1/groups/{group_id}/hod-decision", headers=hod, json={"decision": "APPROVED", "reason": "Approved for capstone"})
    assert approved.status_code == 200, approved.text
    assert approved.json()["final_decision"] == "Approved"
    assert approved.json()["workflow_stage"] == "Completed"


def test_c10_year_batch_filters_and_mixed_year_rejected(client: TestClient) -> None:
    admin = login_as(client, "admin@prakalp.edu")
    coord = login_as(client, "coordinator.cse@prakalp.edu")

    depts = client.get("/api/v1/admin/departments", headers=admin).json()
    cse = next(d for d in depts if d["code"] == "CSE")
    years = client.get("/api/v1/admin/academic-years", headers=admin).json()
    y1 = years[0]
    y2 = client.post("/api/v1/admin/academic-years", headers=admin, json={"name": "2026-2027", "is_active": False}).json()
    b1 = client.get("/api/v1/admin/batches", headers=admin).json()[0]
    b2 = client.post(
        "/api/v1/admin/batches",
        headers=admin,
        json={"department_id": cse["id"], "academic_year_id": y2["id"], "name": "CSE-2027", "semester": "6"},
    ).json()

    # Year/batch query filters work across all dashboard & list endpoints
    g_y1 = client.get(f"/api/v1/groups?academic_year_id={y1['id']}", headers=admin)
    g_y2 = client.get(f"/api/v1/groups?academic_year_id={y2['id']}", headers=admin)
    assert g_y1.status_code == 200 and len(g_y1.json()) >= 1
    assert g_y2.status_code == 200 and len(g_y2.json()) == 0
    assert client.get(f"/api/v1/projects?academic_year_id={y2['id']}", headers=admin).json() == []
    assert client.get(f"/api/v1/dashboard/summary?academic_year_id={y2['id']}", headers=admin).json()["total_groups"] == 0
    assert client.get(f"/api/v1/workspace/overview?batch_id={b2['id']}", headers=admin).json()["total_projects"] == 0
    assert client.get(f"/api/v1/workspace/marks?batch_id={b2['id']}", headers=admin).json() == []
    assert client.get(f"/api/v1/workspace/analytics?academic_year_id={y2['id']}", headers=admin).json()["total_projects"] == 0
    assert client.get(f"/api/v1/groups?batch_id={b1['id']}", headers=coord).status_code == 200

    # Student in y2 batch cannot join a y1 group (409)
    stu_y2 = client.post(
        "/api/v1/admin/users",
        headers=admin,
        json={
            "email": "y2.student@prakalp.edu",
            "password": "StrongPassword123!",
            "full_name": "Year Two Student",
            "role": "STUDENT",
            "status": "ACTIVE",
            "department_id": cse["id"],
            "roll_number": "CSE-2027-01",
        },
    ).json()
    # Attach student profile directly to b2 (y2)
    import uuid
    from app.database import get_db
    from app.models import StudentProfile
    from app.main import app
    from sqlalchemy import select
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    sp = db.scalar(select(StudentProfile).where(StudentProfile.user_id == uuid.UUID(stu_y2["id"])))
    sp.batch_id = uuid.UUID(b2["id"])
    db.commit()

    stu_y2_hdr = login_as(client, "y2.student@prakalp.edu", "StrongPassword123!")
    y1_group = client.post(
        "/api/v1/groups",
        headers=coord,
        json={"name": "Year One Open Group", "academic_year_id": y1["id"], "batch_id": b1["id"]},
    ).json()
    join_attempt = client.post("/api/v1/groups/join", headers=stu_y2_hdr, json={"join_code": y1_group["join_code"]})
    assert join_attempt.status_code == 409, join_attempt.text
    assert "academic year" in join_attempt.json()["detail"].lower()


def test_multi_dimension_dashboard_filters(client: TestClient) -> None:
    admin = login_as(client, "admin@prakalp.edu")
    depts = client.get("/api/v1/admin/departments", headers=admin).json()
    cse = next(d for d in depts if d["code"] == "CSE")
    ece = next(d for d in depts if d["code"] == "ECE")
    y1 = client.get("/api/v1/admin/academic-years", headers=admin).json()[0]

    # Department filter isolates CSE vs ECE
    cse_groups = client.get(f"/api/v1/groups?department_id={cse['id']}", headers=admin).json()
    ece_groups = client.get(f"/api/v1/groups?department_id={ece['id']}", headers=admin).json()
    assert len(cse_groups) >= 1 and all(g["department_id"] == cse["id"] for g in cse_groups)
    assert len(ece_groups) >= 1 and all(g["department_id"] == ece["id"] for g in ece_groups)

    # Semester normalization: "SEM-8" matches seeded "8", "SEM-3" returns empty
    sem8 = client.get("/api/v1/groups?semester=SEM-8", headers=admin).json()
    sem8_num = client.get("/api/v1/groups?semester=8", headers=admin).json()
    sem3 = client.get("/api/v1/groups?semester=SEM-3", headers=admin).json()
    assert len(sem8) >= 1 and len(sem8) == len(sem8_num)
    assert sem3 == []

    # Class filter (case-insensitive)
    fy_projs = client.get("/api/v1/projects?class_name=final%20year", headers=admin).json()
    sy_projs = client.get("/api/v1/projects?class_name=Second%20Year", headers=admin).json()
    assert len(fy_projs) >= 1
    assert sy_projs == []

    # Combined filters across summary, overview, marks, analytics
    qs = f"academic_year_id={y1['id']}&department_id={cse['id']}&semester=SEM-8&class_name=Final%20Year"
    assert client.get(f"/api/v1/dashboard/summary?{qs}", headers=admin).json()["total_groups"] >= 1
    assert client.get(f"/api/v1/workspace/overview?{qs}", headers=admin).json()["total_projects"] >= 1
    assert len(client.get(f"/api/v1/workspace/marks?{qs}", headers=admin).json()) >= 1
    assert client.get(f"/api/v1/workspace/analytics?{qs}", headers=admin).json()["total_projects"] >= 1

    # Mismatched class returns 0 across all endpoints
    qs_empty = f"academic_year_id={y1['id']}&department_id={cse['id']}&semester=SEM-2&class_name=First%20Year"
    assert client.get(f"/api/v1/dashboard/summary?{qs_empty}", headers=admin).json()["total_groups"] == 0
    assert client.get(f"/api/v1/workspace/overview?{qs_empty}", headers=admin).json()["total_projects"] == 0
    assert client.get(f"/api/v1/workspace/marks?{qs_empty}", headers=admin).json() == []
    assert client.get(f"/api/v1/workspace/analytics?{qs_empty}", headers=admin).json()["total_projects"] == 0
