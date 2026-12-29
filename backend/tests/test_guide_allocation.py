from fastapi.testclient import TestClient


def test_coordinator_assigns_guide_and_hod_approves(client: TestClient):
    from tests.conftest import login_as

    admin = login_as(client, "admin@prakalp.edu")
    coordinator = login_as(client, "coordinator.cse@prakalp.edu")
    hod = login_as(client, "hod.cse@prakalp.edu")
    mentor = login_as(client, "faculty@prakalp.edu")
    mentor2 = login_as(client, "faculty2@prakalp.edu")

    groups = client.get("/api/v1/groups", headers=coordinator)
    assert groups.status_code == 200
    group_id = groups.json()[0]["id"]

    users = client.get("/api/v1/admin/users?role=MENTOR", headers=admin)
    assert users.status_code == 200
    faculty_id = next(u["id"] for u in users.json() if u["email"] == "faculty@prakalp.edu")
    faculty2_id = next(u["id"] for u in users.json() if u["email"] == "faculty2@prakalp.edu")

    # Admin cannot assign guides
    assert client.post(f"/api/v1/groups/{group_id}/guide", json={"faculty_id": faculty_id, "is_primary": True}, headers=admin).status_code == 403
    assign = client.post(f"/api/v1/groups/{group_id}/guide", json={"faculty_id": faculty_id, "is_primary": True}, headers=coordinator)
    assert assign.status_code == 200, assign.text
    alloc = next(a for a in assign.json()["guide_allocations"] if a["faculty_id"] == faculty_id)
    assert alloc["mentor_status"] == "PENDING"
    assert alloc["approved_by_hod"] is False

    # C7: HOD cannot approve before mentor accepts; wrong mentor cannot respond
    assert client.post(f"/api/v1/groups/{group_id}/guide/{alloc['id']}/approve", headers=hod).status_code == 409
    assert client.post(f"/api/v1/groups/{group_id}/guide/{alloc['id']}/respond", json={"action": "ACCEPT"}, headers=mentor2).status_code == 403

    # C7: Mentor declines -> returns group to Coordinator Review
    decline = client.post(
        f"/api/v1/groups/{group_id}/guide/{alloc['id']}/respond",
        json={"action": "DECLINE", "reason": "Schedule conflict"},
        headers=mentor,
    )
    assert decline.status_code == 200, decline.text
    assert decline.json()["workflow_stage"] == "Coordinator Review"
    declined_alloc = next(a for a in decline.json()["guide_allocations"] if a["id"] == alloc["id"])
    assert declined_alloc["mentor_status"] == "DECLINED"
    assert declined_alloc["is_primary"] is False

    # Coordinator assigns mentor2 (reason required outside 1st pref), mentor2 accepts
    assign2 = client.post(
        f"/api/v1/groups/{group_id}/guide",
        json={"faculty_id": faculty2_id, "is_primary": True, "reason": "First guide declined"},
        headers=coordinator,
    )
    assert assign2.status_code == 200, assign2.text
    alloc2 = next(a for a in assign2.json()["guide_allocations"] if a["faculty_id"] == faculty2_id)
    accept = client.post(
        f"/api/v1/groups/{group_id}/guide/{alloc2['id']}/respond",
        json={"action": "ACCEPT", "reason": "Happy to mentor"},
        headers=mentor2,
    )
    assert accept.status_code == 200, accept.text
    assert any(a["id"] == alloc2["id"] and a["mentor_status"] == "ACCEPTED" for a in accept.json()["guide_allocations"])

    # Admin still cannot approve; HOD now approves cleanly
    assert client.post(f"/api/v1/groups/{group_id}/guide/{alloc2['id']}/approve", headers=admin).status_code == 403
    approve = client.post(f"/api/v1/groups/{group_id}/guide/{alloc2['id']}/approve", headers=hod)
    assert approve.status_code == 200, approve.text
    assert any(a["id"] == alloc2["id"] and a["approved_by_hod"] is True for a in approve.json()["guide_allocations"])


def test_c7_max_groups_enforced_on_accept_and_assign(client: TestClient):
    from tests.conftest import login_as

    admin = login_as(client, "admin@prakalp.edu")
    coordinator = login_as(client, "coordinator.cse@prakalp.edu")
    users = client.get("/api/v1/admin/users?role=MENTOR", headers=admin).json()
    fac2_id = next(u["id"] for u in users if u["email"] == "faculty2@prakalp.edu")

    # Set max_groups=1 for faculty2
    prof = client.patch(f"/api/v1/admin/faculty/{fac2_id}/profile", headers=admin, json={"max_groups": 1})
    assert prof.status_code == 200, prof.text

    g1 = client.post("/api/v1/groups", headers=coordinator, json={"name": "Cap Group 1"}).json()
    g2 = client.post("/api/v1/groups", headers=coordinator, json={"name": "Cap Group 2"}).json()

    a1 = client.post(f"/api/v1/groups/{g1['id']}/guide", headers=coordinator, json={"faculty_id": fac2_id, "is_primary": True})
    assert a1.status_code == 200, a1.text
    # Assigning second group beyond capacity must fail with 400
    a2 = client.post(f"/api/v1/groups/{g2['id']}/guide", headers=coordinator, json={"faculty_id": fac2_id, "is_primary": True})
    assert a2.status_code == 400
