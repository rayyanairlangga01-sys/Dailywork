from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


def create_account(client):
    email = f"study-{uuid4().hex[:12]}@example.com"
    password = "study-password123"
    registered = client.post("/api/auth/register", json={
        "name": "Study Tester", "email": email, "password": password
    })
    assert registered.status_code == 200, registered.text
    login = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    return {"dw_session": login.cookies.get("dw_session")}


def test_note_create_update_list_and_delete_lifecycle():
    with TestClient(app) as client:
        cookies = create_account(client)
        created = client.post("/api/study/notes", cookies=cookies, json={
            "course": "  Calculus ", "title": " Limits ", "content": "Definition and examples"
        })
        assert created.status_code == 200, created.text
        note = created.json()
        assert note["course"] == "Calculus"
        assert note["title"] == "Limits"

        listed = client.get("/api/study/notes", cookies=cookies)
        assert listed.status_code == 200
        assert any(item["id"] == note["id"] for item in listed.json())

        updated = client.put(f"/api/study/notes/{note['id']}", cookies=cookies, json={
            "course": "Calculus II", "title": "Derivatives", "content": "Updated content"
        })
        assert updated.status_code == 200, updated.text
        assert updated.json()["title"] == "Derivatives"
        assert updated.json()["content"] == "Updated content"

        deleted = client.delete(f"/api/study/notes/{note['id']}", cookies=cookies)
        assert deleted.status_code == 200
        assert all(item["id"] != note["id"] for item in client.get("/api/study/notes", cookies=cookies).json())
        assert client.delete(f"/api/study/notes/{note['id']}", cookies=cookies).status_code == 404


def test_study_plan_create_list_and_delete_lifecycle():
    with TestClient(app) as client:
        cookies = create_account(client)
        created = client.post("/api/study/plans", cookies=cookies, json={
            "name": "UTS preparation", "subjects": ["Math", "Physics"], "daily_minutes": 90
        })
        assert created.status_code == 200, created.text
        plan = created.json()
        assert plan["name"] == "UTS preparation"
        assert plan["subjects"] == ["Math", "Physics"]
        assert plan["sessions"]
        assert plan["sessions"][0]["minutes"] == 90

        listed = client.get("/api/study/plans", cookies=cookies)
        assert listed.status_code == 200
        assert any(item["id"] == plan["id"] for item in listed.json())

        deleted = client.delete(f"/api/study/plans/{plan['id']}", cookies=cookies)
        assert deleted.status_code == 200
        assert all(item["id"] != plan["id"] for item in client.get("/api/study/plans", cookies=cookies).json())
        assert client.delete(f"/api/study/plans/{plan['id']}", cookies=cookies).status_code == 404


def test_study_plan_rejects_empty_subjects_and_out_of_range_daily_minutes():
    with TestClient(app) as client:
        cookies = create_account(client)
        for payload in (
            {"name": "Empty subjects", "subjects": [" ", ""]},
            {"name": "Too short", "subjects": ["Math"], "daily_minutes": 5},
            {"name": "Too long", "subjects": ["Math"], "daily_minutes": 601},
        ):
            response = client.post("/api/study/plans", cookies=cookies, json=payload)
            assert response.status_code == 422


def test_notes_and_study_plans_are_isolated_between_accounts():
    with TestClient(app) as client:
        owner = create_account(client)
        other = create_account(client)

        note_response = client.post("/api/study/notes", cookies=owner, json={
            "course": "Physics", "title": "Private notes", "content": "Owner-only material"
        })
        assert note_response.status_code == 200
        note_id = note_response.json()["id"]

        plan_response = client.post("/api/study/plans", cookies=owner, json={
            "name": "Private plan", "subjects": ["Physics"], "daily_minutes": 45
        })
        assert plan_response.status_code == 200
        plan_id = plan_response.json()["id"]

        assert all(item["id"] != note_id for item in client.get("/api/study/notes", cookies=other).json())
        assert all(item["id"] != plan_id for item in client.get("/api/study/plans", cookies=other).json())

        assert client.put(f"/api/study/notes/{note_id}", cookies=other, json={
            "course": "Hacked", "title": "Hacked", "content": "Hacked"
        }).status_code == 404
        assert client.delete(f"/api/study/notes/{note_id}", cookies=other).status_code == 404
        assert client.delete(f"/api/study/plans/{plan_id}", cookies=other).status_code == 404

        owner_notes = client.get("/api/study/notes", cookies=owner).json()
        owner_plans = client.get("/api/study/plans", cookies=owner).json()
        assert any(item["id"] == note_id and item["title"] == "Private notes" for item in owner_notes)
        assert any(item["id"] == plan_id and item["name"] == "Private plan" for item in owner_plans)
