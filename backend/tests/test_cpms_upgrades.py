"""Integration tests for CPMS upgrades: RBAC fixes, ERP import, equal-workload auto-suggest, marks visibility, attendance, and Principal queries."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import login_as

VALID_PDF = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<< /Root 1 0 R >>\n%%EOF\n"


def test_erp_import_preview_duplicate_resolution_and_confirm(client: TestClient) -> None:
    admin = login_as(client, "admin@prakalp.edu")
    csv_content = (
        "full_name,email,roll_number,department,class_name,semester,section\n"
        "New ERP Student,erp.new1@prakalp.edu,CSE-2026-881,CSE,Final Year,8,A\n"
        "Aarav Patil,different.email@prakalp.edu,CSE-2026-882,CSE,Final Year,8,A\n"
        "Invalid Row,not-an-email,,CSE,Final Year,8,A\n"
    ).encode("utf-8")

    # Non-admin (student) cannot access ERP import
    stu = login_as(client, "student@prakalp.edu")
    assert (
        client.post(
            "/api/v1/admin/imports/preview",
            headers=stu,
            data={"import_type": "STUDENT"},
            files={"file": ("students.csv", csv_content, "text/csv")},
        ).status_code
        == 403
    )

    prev = client.post(
        "/api/v1/admin/imports/preview",
        headers=admin,
        data={"import_type": "STUDENT"},
        files={"file": ("students.csv", csv_content, "text/csv")},
    )
    assert prev.status_code == 201, prev.text
    detail = prev.json()
    assert detail["total_rows"] == 3
    assert detail["valid_rows"] == 1
    assert detail["invalid_rows"] == 1
    assert len(detail["errors"]) >= 1

    # Download error CSV
    err_csv = client.get(f"/api/v1/admin/imports/batches/{detail['id']}/errors-csv", headers=admin)
    assert err_csv.status_code == 200
    assert "row_number" in err_csv.text

    # Resolve any duplicate candidates if matched
    for dup in detail["duplicates"]:
        res = client.post(
            f"/api/v1/admin/imports/duplicates/{dup['id']}/resolve",
            headers=admin,
            json={"action": "CREATE_NEW", "note": "Distinct person confirmed by Admin"},
        )
        assert res.status_code == 200
        assert res.json()["resolution_status"] == "CREATED_NEW"

    confirmed = client.post(f"/api/v1/admin/imports/batches/{detail['id']}/confirm", headers=admin)
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "COMPLETED"
    assert confirmed.json()["inserted_rows"] >= 1


def test_faculty_max_groups_and_equal_workload_auto_suggest(client: TestClient) -> None:
    admin = login_as(client, "admin@prakalp.edu")
    coord = login_as(client, "coordinator.cse@prakalp.edu")

    guides = client.get("/api/v1/groups/faculty-guides", headers=coord).json()
    assert len(guides) >= 2
    fac1 = guides[0]["id"]

    # Admin updates max_groups on fac1
    upd = client.patch(
        f"/api/v1/admin/faculty/{fac1}/profile",
        headers=admin,
        json={"max_groups": 6, "designation": "Associate Professor"},
    )
    assert upd.status_code == 200, upd.text
    assert upd.json()["max_groups"] == 6

    # Coordinator requests equal-workload suggestions (must NOT auto-save)
    sugg = client.post("/api/v1/groups/auto-assign-suggest", headers=coord, json={"group_ids": []})
    assert sugg.status_code == 200, sugg.text
    assert isinstance(sugg.json(), list)


def test_principal_queries_and_marks_visibility_rbac(client: TestClient) -> None:
    admin = login_as(client, "admin@prakalp.edu")
    principal = login_as(client, "principal@prakalp.edu")
    hod = login_as(client, "hod.cse@prakalp.edu")
    coord = login_as(client, "coordinator.cse@prakalp.edu")

    # Principal cannot approve/reject projects or select proposals (read-only + queries)
    assert client.post("/api/v1/groups/00000000-0000-0000-0000-000000000001/hod-decision", headers=principal, json={"decision": "APPROVED"}).status_code == 403
    assert client.post("/api/v1/groups/00000000-0000-0000-0000-000000000001/select-proposal", headers=principal, json={"proposal_id": "00000000-0000-0000-0000-000000000001"}).status_code == 403

    # Principal sends remark/query to Coordinator
    q = client.post(
        "/api/v1/workspace/queries",
        headers=principal,
        json={"subject": "Review Round 1 Status", "message": "Please confirm completion date for CSE groups."},
    )
    assert q.status_code == 201, q.text
    qid = q.json()["id"]

    # Coordinator responds
    resp = client.post(
        f"/api/v1/workspace/queries/{qid}/respond",
        headers=coord,
        json={"response": "Round 1 is scheduled for Friday 10 AM."},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "RESPONDED"

    # HOD requests marks visibility -> Admin toggles visibility
    depts = client.get("/api/v1/admin/departments", headers=admin).json()
    cse_id = next(d["id"] for d in depts if d["code"] == "CSE")
    req_vis = client.post(
        "/api/v1/admin/marks-visibility/request",
        headers=hod,
        json={"department_id": cse_id, "note": "CSE Sem 8 marks verified and ready for student view."},
    )
    assert req_vis.status_code == 201, req_vis.text
    vis_id = req_vis.json()["id"]
    assert req_vis.json()["is_visible"] is False

    # HOD cannot toggle visibility directly
    assert client.patch(f"/api/v1/admin/marks-visibility/{vis_id}", headers=hod, json={"is_visible": True}).status_code == 403

    # Admin enables visibility
    pub = client.patch(f"/api/v1/admin/marks-visibility/{vis_id}", headers=admin, json={"is_visible": True})
    assert pub.status_code == 200, pub.text
    assert pub.json()["is_visible"] is True

    # Coordinator creates review round
    rr = client.post(
        "/api/v1/workspace/review-rounds",
        headers=coord,
        json={"name": "Review Round 1", "round_number": 1, "max_marks": 50, "instructions": "Bring architecture slides."},
    )
    assert rr.status_code == 201, rr.text
    assert rr.json()["name"] == "Review Round 1"


def test_bulk_import_mixed_autosort_error_fix_duplicate_delete_directory_and_history_delete(client: TestClient) -> None:
    admin = login_as(client, "admin@prakalp.edu")
    stu = login_as(client, "student@prakalp.edu")

    mixed_csv = (
        "role,full_name,email,roll_number,erp_id,department,class_name,semester,section,phone,designation,max_groups\n"
        "STUDENT,Zara Khan,zara.aids@prakalp.edu,AIDS-2026-01,ERP-A1,AIDS,Third Year,sem 6,div b,9000000001,,\n"
        "MENTOR,Dr. Kabir Rao,kabir.fac@prakalp.edu,,FAC-901,AIDS,,,,9000000002,Professor,5\n"
        "STUDENT,Aarav Patil,dup.aarav.mix@prakalp.edu,CSE-2026-991,ERP-D1,CSE,Final Year,8,a,9000000003,,\n"
        "STUDENT,Riya Deshmukh, riya.fix@prakalp.edu ,,ERP-F1,CSE,Final Year,8,A,9000000004,,\n"
    ).encode("utf-8")

    # 1. Mixed upload + auto-sorting
    prev = client.post(
        "/api/v1/admin/imports/preview",
        headers=admin,
        data={"import_type": "MIXED"},
        files={"file": ("mixed_all_depts.csv", mixed_csv, "text/csv")},
    )
    assert prev.status_code == 201, prev.text
    detail = prev.json()
    batch_id = detail["id"]
    assert detail["import_type"] == "MIXED"
    assert detail["total_rows"] == 4
    assert detail["valid_rows"] == 2
    assert detail["duplicate_rows"] == 1
    assert detail["invalid_rows"] == 1

    breakdown = detail["summary_breakdown"]
    assert breakdown["students"] == 3
    assert breakdown["faculty"] == 1
    assert "AIDS" in breakdown["auto_create_departments"]

    # Verify deterministic sorting: AIDS before CSE
    depts_in_order = [r["department"] for r in detail["preview_rows"]]
    assert depts_in_order[0] == "AIDS"
    assert depts_in_order[-1] == "CSE"

    # 2. Inline error solver: fix missing roll number on Riya
    err_id = detail["errors"][0]["id"]
    fixed = client.post(
        f"/api/v1/admin/imports/batches/{batch_id}/errors/{err_id}/fix",
        headers=admin,
        json={"roll_number": "CSE-2026-992", "email": "riya.fix@prakalp.edu"},
    )
    assert fixed.status_code == 200, fixed.text
    fixed_detail = fixed.json()
    assert fixed_detail["invalid_rows"] == 0
    assert fixed_detail["valid_rows"] == 3

    # 3. Duplicate Delete button (remove duplicate from batch without importing)
    dup_id = fixed_detail["duplicates"][0]["id"]
    del_dup = client.post(
        f"/api/v1/admin/imports/duplicates/{dup_id}/resolve",
        headers=admin,
        json={"action": "DELETE", "note": "Do not import now"},
    )
    assert del_dup.status_code == 200, del_dup.text
    assert del_dup.json()["resolution_status"] == "DELETED"

    after_dup_del = client.get(f"/api/v1/admin/imports/batches/{batch_id}", headers=admin).json()
    assert after_dup_del["duplicate_rows"] == 0
    assert len(after_dup_del["duplicates"]) == 0

    # 4. Confirm batch -> creates both students and faculty + auto-creates AIDS dept
    confirmed = client.post(f"/api/v1/admin/imports/batches/{batch_id}/confirm", headers=admin)
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "COMPLETED"
    assert confirmed.json()["inserted_rows"] == 3

    # 5. Directory listing + filters + student/faculty removal
    assert client.get("/api/v1/admin/directory", headers=stu).status_code == 403
    dir_aids = client.get("/api/v1/admin/directory?department=AIDS", headers=admin)
    assert dir_aids.status_code == 200, dir_aids.text
    aids_users = dir_aids.json()
    assert len(aids_users) == 2
    zara = next(u for u in aids_users if u["email"] == "zara.aids@prakalp.edu")
    kabir = next(u for u in aids_users if u["email"] == "kabir.fac@prakalp.edu")
    assert zara["semester"] == "SEM-6"
    assert zara["section"] == "B"
    assert kabir["role"] == "MENTOR"

    # Student cannot delete users
    assert client.delete(f"/api/v1/admin/users/{zara['id']}", headers=stu).status_code == 403
    # Admin deletes single student
    assert client.delete(f"/api/v1/admin/users/{zara['id']}", headers=admin).status_code == 200
    # Admin bulk-deletes faculty + attempts self (should skip admin)
    me_id = client.get("/api/v1/auth/me", headers=admin).json()["id"]
    bdel = client.post(
        "/api/v1/admin/users/bulk-delete",
        headers=admin,
        json={"user_ids": [kabir["id"], me_id]},
    )
    assert bdel.status_code == 200, bdel.text
    assert bdel.json()["deleted_count"] == 1
    assert len(bdel.json()["skipped"]) == 1

    # 6. Upload second batch consecutively (multi-upload) + delete history batch particularly
    second_csv = (
        "full_name,email,roll_number,department\n"
        "Bad Second Row,bad-email,,CSE\n"
    ).encode("utf-8")
    prev2 = client.post(
        "/api/v1/admin/imports/preview",
        headers=admin,
        data={"import_type": "STUDENT"},
        files={"file": ("second_upload.csv", second_csv, "text/csv")},
    )
    assert prev2.status_code == 201, prev2.text
    batch2_id = prev2.json()["id"]

    # Bulk auto-trim + clear errors
    trim = client.post(
        f"/api/v1/admin/imports/batches/{batch2_id}/errors/bulk-action",
        headers=admin,
        json={"action": "AUTO_TRIM_EMAILS"},
    )
    assert trim.status_code == 200
    cleared = client.post(
        f"/api/v1/admin/imports/batches/{batch2_id}/errors/bulk-action",
        headers=admin,
        json={"action": "DELETE_ALL"},
    )
    assert cleared.status_code == 200
    assert cleared.json()["invalid_rows"] == 0

    # Student cannot delete import history
    assert client.delete(f"/api/v1/admin/imports/batches/{batch2_id}", headers=stu).status_code == 403
    # Admin deletes second history batch only
    del_hist = client.delete(f"/api/v1/admin/imports/batches/{batch2_id}", headers=admin)
    assert del_hist.status_code == 200
    assert client.get(f"/api/v1/admin/imports/batches/{batch2_id}", headers=admin).status_code == 404
    # First batch still intact
    assert client.get(f"/api/v1/admin/imports/batches/{batch_id}", headers=admin).status_code == 200


def test_student_multidept_row_edit_delete_and_directory_edit(client: TestClient) -> None:
    admin = login_as(client, "admin@prakalp.edu")
    stu = login_as(client, "student@prakalp.edu")

    csv_data = (
        "full_name,email,roll_number,department,class_name,semester,section,phone\n"
        "Karan More,karan.me@prakalp.edu,ME-2026-01,ME,Final Year,8,A,9111111111\n"
        "Neha Jain,neha.it@prakalp.edu,IT-2026-02,IT,Third Year,6,B,9222222222\n"
    ).encode("utf-8")

    prev = client.post(
        "/api/v1/admin/imports/preview",
        headers=admin,
        data={"import_type": "STUDENT"},
        files={"file": ("students_all_depts.csv", csv_data, "text/csv")},
    )
    assert prev.status_code == 201, prev.text
    detail = prev.json()
    bid = detail["id"]
    assert detail["valid_rows"] == 2

    # Edit row #2 (Karan) department & class via PATCH preview row
    edited = client.patch(
        f"/api/v1/admin/imports/batches/{bid}/rows/2",
        headers=admin,
        json={"department": "CSE", "class_name": "Third Year", "semester": "6", "section": "B"},
    )
    assert edited.status_code == 200, edited.text
    karan_row = next(r for r in edited.json()["preview_rows"] if r["row_number"] == 2)
    assert karan_row["department"] == "CSE"
    assert karan_row["semester"] == "SEM-6"

    # Delete row #3 (Neha) before commit via DELETE preview row
    deleted_row = client.delete(f"/api/v1/admin/imports/batches/{bid}/rows/3", headers=admin)
    assert deleted_row.status_code == 200, deleted_row.text
    assert deleted_row.json()["valid_rows"] == 1
    assert deleted_row.json()["total_rows"] == 1

    # Commit remaining student
    confirmed = client.post(f"/api/v1/admin/imports/batches/{bid}/confirm", headers=admin)
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["inserted_rows"] == 1

    # Edit committed student in Existing Directory
    karan = next(
        u for u in client.get("/api/v1/admin/directory?role=STUDENT", headers=admin).json()
        if u["email"] == "karan.me@prakalp.edu"
    )
    assert client.patch(f"/api/v1/admin/directory/{karan['id']}", headers=stu, json={"full_name": "Hack"}).status_code == 403
    upd = client.patch(
        f"/api/v1/admin/directory/{karan['id']}",
        headers=admin,
        json={"class_name": "Final Year", "semester": "8", "section": "A", "department": "CSE"},
    )
    assert upd.status_code == 200, upd.text
    assert upd.json()["class_name"] == "Final Year"
    assert upd.json()["semester"] == "SEM-8"
    assert upd.json()["section"] == "A"


def test_scoped_dept_class_upload_and_single_user_insert(client: TestClient) -> None:
    admin = login_as(client, "admin@prakalp.edu")
    stu = login_as(client, "student@prakalp.edu")

    # Minimal CSV without department/class/semester columns -> stamped by form targets
    scoped_csv = (
        "full_name,email,roll_number\n"
        "Omkar Joshi,omkar.civil@prakalp.edu,CIV-2026-01\n"
    ).encode("utf-8")
    prev = client.post(
        "/api/v1/admin/imports/preview",
        headers=admin,
        data={
            "import_type": "STUDENT",
            "target_department": "CIVIL",
            "target_class_name": "Third Year",
            "target_semester": "6",
            "target_section": "A",
        },
        files={"file": ("civil_ty.csv", scoped_csv, "text/csv")},
    )
    assert prev.status_code == 201, prev.text
    row = prev.json()["preview_rows"][0]
    assert row["department"] == "CIVIL"
    assert row["class_name"] == "Third Year"
    assert row["semester"] == "SEM-6"
    assert row["section"] == "A"

    # Single Student & Faculty insert via POST /admin/directory
    assert client.post(
        "/api/v1/admin/directory",
        headers=stu,
        json={"role": "STUDENT", "full_name": "Hack", "email": "hack@prakalp.edu", "roll_number": "H-1"},
    ).status_code == 403

    new_stu = client.post(
        "/api/v1/admin/directory",
        headers=admin,
        json={
            "role": "STUDENT",
            "full_name": "Pooja Kulkarni",
            "email": "pooja.single@prakalp.edu",
            "roll_number": "CSE-2026-777",
            "department": "CSE",
            "class_name": "Final Year",
            "semester": "8",
            "section": "B",
        },
    )
    assert new_stu.status_code == 201, new_stu.text
    assert new_stu.json()["semester"] == "SEM-8"
    assert new_stu.json()["section"] == "B"

    # Duplicate email blocked with 409
    assert client.post(
        "/api/v1/admin/directory",
        headers=admin,
        json={"role": "STUDENT", "full_name": "Dup", "email": "pooja.single@prakalp.edu", "roll_number": "CSE-2026-778", "department": "CSE"},
    ).status_code == 409

    new_fac = client.post(
        "/api/v1/admin/directory",
        headers=admin,
        json={
            "role": "MENTOR",
            "full_name": "Dr. Amit Sawant",
            "email": "amit.single@prakalp.edu",
            "department": "ECE",
            "erp_id": "FAC-777",
            "designation": "Professor",
            "max_groups": 5,
        },
    )
    assert new_fac.status_code == 201, new_fac.text
    assert new_fac.json()["role"] == "MENTOR"
    assert new_fac.json()["max_groups"] == 5


def test_imported_faculty_and_students_appear_in_preferences_and_allocations(client: TestClient) -> None:
    admin = login_as(client, "admin@prakalp.edu")

    # 1. Import 3 mentors in CSE (including one with HOD role — must STILL receive MENTOR role!)
    fac_csv = (
        "role,full_name,email,department,erp_id,designation,max_groups\n"
        "MENTOR,Dr. Sync Alpha,sync.alpha@prakalp.edu,CSE,FAC-S1,Associate Professor,4\n"
        "HOD,Dr. Sync Beta,sync.beta@prakalp.edu,CSE,FAC-S2,Professor & HOD,3\n"
        "MENTOR,Prof. Sync Gamma,sync.gamma@prakalp.edu,,FAC-S3,Assistant Professor,5\n"
    ).encode("utf-8")
    pf = client.post(
        "/api/v1/admin/imports/preview",
        headers=admin,
        data={"import_type": "MENTOR"},
        files={"file": ("fac_sync.csv", fac_csv, "text/csv")},
    )
    assert pf.status_code == 201, pf.text
    cf = client.post(f"/api/v1/admin/imports/batches/{pf.json()['id']}/confirm", headers=admin)
    assert cf.status_code == 200, cf.text
    assert cf.json()["inserted_rows"] == 3

    # 2. Import 2 students in CSE
    stu_csv = (
        "full_name,email,roll_number,department,class_name,semester,section\n"
        "Sync Student One,sync.s1@prakalp.edu,CSE-2026-S1,CSE,Final Year,8,A\n"
        "Sync Student Two,sync.s2@prakalp.edu,CSE-2026-S2,CSE,Final Year,8,A\n"
    ).encode("utf-8")
    ps = client.post(
        "/api/v1/admin/imports/preview",
        headers=admin,
        data={"import_type": "STUDENT"},
        files={"file": ("stu_sync.csv", stu_csv, "text/csv")},
    )
    assert ps.status_code == 201, ps.text
    cs = client.post(f"/api/v1/admin/imports/batches/{ps.json()['id']}/confirm", headers=admin)
    assert cs.status_code == 200, cs.text
    assert cs.json()["inserted_rows"] == 2

    # 3. Coordinator sees all 3 imported faculty (including HOD & dept-less faculty!) in guide list
    coord = login_as(client, "coordinator.cse@prakalp.edu")
    guides = client.get("/api/v1/groups/faculty-guides", headers=coord)
    assert guides.status_code == 200, guides.text
    guide_emails = {g["email"]: g for g in guides.json()}
    assert "sync.alpha@prakalp.edu" in guide_emails
    assert "sync.beta@prakalp.edu" in guide_emails
    assert "sync.gamma@prakalp.edu" in guide_emails
    assert guide_emails["sync.beta@prakalp.edu"]["max_groups"] == 3

    # 4. Imported students appear in eligible-students and unassigned-students
    eligible = client.get("/api/v1/groups/eligible-students?q=sync.s", headers=coord)
    assert eligible.status_code == 200, eligible.text
    elig_emails = {s["email"] for s in eligible.json()}
    assert "sync.s1@prakalp.edu" in elig_emails
    assert "sync.s2@prakalp.edu" in elig_emails

    # 5. Coordinator creates a group & saves all 3 imported faculty as Guide Preferences
    depts = client.get("/api/v1/admin/departments", headers=admin).json()
    cse_id = next(d["id"] for d in depts if d["code"] == "CSE")
    grp = client.post("/api/v1/groups", headers=coord, json={"name": "Sync Squad", "department_id": cse_id})
    assert grp.status_code == 201, grp.text
    gid = grp.json()["id"]

    pref_ids = [
        guide_emails["sync.alpha@prakalp.edu"]["id"],
        guide_emails["sync.beta@prakalp.edu"]["id"],
        guide_emails["sync.gamma@prakalp.edu"]["id"],
    ]
    prefs = client.put(f"/api/v1/groups/{gid}/guide-preferences", headers=coord, json={"faculty_ids": pref_ids})
    assert prefs.status_code == 200, prefs.text
    assert len(prefs.json()["guide_preferences"]) == 3

    # 6. Coordinator sees auto-assign suggestion and allocates imported faculty as primary guide
    sugg = client.post("/api/v1/groups/auto-assign-suggest", headers=coord, json={"group_ids": [gid]})
    assert sugg.status_code == 200, sugg.text
    assert len(sugg.json()) == 1
    assert sugg.json()[0]["suggested_faculty_id"] is not None

    alloc = client.post(
        f"/api/v1/groups/{gid}/guide",
        headers=coord,
        json={"faculty_id": pref_ids[0], "is_primary": True},
    )
    assert alloc.status_code == 200, alloc.text
    assert any(a["faculty_id"] == pref_ids[0] for a in alloc.json()["guide_allocations"])

    # 7. Editing faculty department syncs UserRoleAssignment.department_id -> appears in ECE!
    alpha_id = guide_emails["sync.alpha@prakalp.edu"]["id"]
    upd_dept = client.patch(
        f"/api/v1/admin/directory/{alpha_id}",
        headers=admin,
        json={"department": "ECE"},
    )
    assert upd_dept.status_code == 200, upd_dept.text
    ece_id = next(d["id"] for d in client.get("/api/v1/admin/departments", headers=admin).json() if d["code"] == "ECE")
    ece_guides = client.get(f"/api/v1/groups/faculty-guides?department_id={ece_id}", headers=admin).json()
    assert any(g["id"] == alpha_id for g in ece_guides)


def test_role_governance_deptless_faculty_admin_hod_coordinator(client: TestClient) -> None:
    admin = login_as(client, "admin@prakalp.edu")
    hod = login_as(client, "hod.cse@prakalp.edu")
    coord = login_as(client, "coordinator.cse@prakalp.edu")

    # 1. Upload faculty WITHOUT department column
    fac_csv = (
        "full_name,email,erp_id,designation,phone,max_groups\n"
        "Dr. Unassigned Gov,gov.fac@prakalp.edu,FAC-GOV1,Assistant Professor,9800000001,4\n"
    ).encode("utf-8")
    prev = client.post(
        "/api/v1/admin/imports/preview",
        headers=admin,
        data={"import_type": "MENTOR"},
        files={"file": ("faculty_no_dept.csv", fac_csv, "text/csv")},
    )
    assert prev.status_code == 201, prev.text
    conf = client.post(f"/api/v1/admin/imports/batches/{prev.json()['id']}/confirm", headers=admin)
    assert conf.status_code == 200 and conf.json()["inserted_rows"] == 1

    # Admin assigns department, designation & max_groups post-upload
    fac_row = next(
        u for u in client.get("/api/v1/admin/directory?role=MENTOR", headers=admin).json()
        if u["email"] == "gov.fac@prakalp.edu"
    )
    assert fac_row["department_code"] is None
    upd = client.patch(
        f"/api/v1/admin/directory/{fac_row['id']}",
        headers=admin,
        json={"department": "CSE", "designation": "Associate Professor", "max_groups": 6},
    )
    assert upd.status_code == 200, upd.text
    assert upd.json()["department_code"] == "CSE"
    assert upd.json()["max_groups"] == 6

    # 2. Admin can ONLY assign PRINCIPAL or HOD via PATCH /admin/users/{id}
    assert client.patch(f"/api/v1/admin/users/{fac_row['id']}", headers=admin, json={"role": "COORDINATOR"}).status_code == 403
    assert client.patch(f"/api/v1/admin/users/{fac_row['id']}", headers=admin, json={"role": "ADMIN"}).status_code == 403
    assert client.patch(f"/api/v1/admin/users/{fac_row['id']}", headers=admin, json={"role": "STUDENT"}).status_code == 403

    # Admin promotes mentor to HOD -> retains MENTOR role too!
    promote_hod = client.patch(
        f"/api/v1/admin/users/{fac_row['id']}",
        headers=admin,
        json={"role": "HOD", "is_primary": True},
    )
    assert promote_hod.status_code == 200, promote_hod.text
    assert "HOD" in promote_hod.json()["roles"]
    assert "MENTOR" in promote_hod.json()["roles"]

    # Only one active Principal allowed at a time -> 409 while seeded Principal is active
    assert client.patch(
        f"/api/v1/admin/users/{fac_row['id']}",
        headers=admin,
        json={"role": "PRINCIPAL", "is_primary": True},
    ).status_code == 409

    # Disable current Principal, then promoting the new Principal succeeds
    existing_prin = next(
        u for u in client.get("/api/v1/admin/users", headers=admin).json()
        if "PRINCIPAL" in u["roles"] and u["status"] == "ACTIVE"
    )
    assert client.patch(f"/api/v1/admin/users/{existing_prin['id']}", headers=admin, json={"status": "SUSPENDED"}).status_code == 200
    promote_prin = client.patch(
        f"/api/v1/admin/users/{fac_row['id']}",
        headers=admin,
        json={"role": "PRINCIPAL", "is_primary": True},
    )
    assert promote_prin.status_code == 200, promote_prin.text
    assert "PRINCIPAL" in promote_prin.json()["roles"]

    # 3. ONLY HOD can assign Coordinators (Admin gets 403!)
    batches = client.get("/api/v1/workspace/coordinators", headers=hod).json()
    assert len(batches) >= 1
    b = batches[0]
    fac_opt = next(f for f in b["eligible_faculty"] if "faculty@" in f["email"])
    assert client.post(
        "/api/v1/workspace/coordinators/assign",
        headers=admin,
        json={"batch_id": b["batch_id"], "coordinator_id": fac_opt["id"]},
    ).status_code == 403
    assert client.post(
        "/api/v1/workspace/coordinators/assign",
        headers=hod,
        json={"batch_id": b["batch_id"], "coordinator_id": fac_opt["id"]},
    ).status_code == 200

    # 4. ONLY Coordinator can assign Faculty to Student Groups (Admin & HOD get 403!)
    depts = client.get("/api/v1/admin/departments", headers=admin).json()
    cse_id = next(d["id"] for d in depts if d["code"] == "CSE")
    grp = client.post("/api/v1/groups", headers=coord, json={"name": "Gov Squad", "department_id": cse_id})
    assert grp.status_code == 201, grp.text
    gid = grp.json()["id"]
    assert client.post(f"/api/v1/groups/{gid}/guide", headers=admin, json={"faculty_id": fac_opt["id"], "is_primary": True}).status_code == 403
    assert client.post(f"/api/v1/groups/{gid}/guide", headers=hod, json={"faculty_id": fac_opt["id"], "is_primary": True}).status_code == 403
    assert client.post(f"/api/v1/groups/{gid}/guide", headers=coord, json={"faculty_id": fac_opt["id"], "is_primary": True}).status_code == 200
