from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_register_login_and_task_ownership():
    suffix = uuid4().hex[:10]
    email_a = f"student-{suffix}@example.com"
    email_b = f"other-{suffix}@example.com"
    for email in (email_a, email_b):
        r = client.post("/api/auth/register", json={"name": "Student Test", "email": email, "password": "password123"})
        assert r.status_code == 200, r.text

    login = client.post("/api/auth/login", json={"email": email_a, "password": "password123"})
    assert login.status_code == 200
    assert login.cookies.get("dw_session")
    client.cookies.update(login.cookies)
    task = client.post("/api/tasks", json={"title": "Integration task", "priority": "high", "status": "pending"})
    assert task.status_code == 200, task.text
    task_id = task.json()["id"]
    assert any(item["id"] == task_id for item in client.get("/api/tasks").json())

    login_b = client.post("/api/auth/login", json={"email": email_b, "password": "password123"})
    assert login_b.status_code == 200
    client.cookies.update(login_b.cookies)
    assert client.get("/api/tasks").json() == []
    assert client.put(f"/api/tasks/{task_id}", json={"title": "Hijack", "priority": "low", "status": "done"}).status_code == 404
    assert client.delete(f"/api/tasks/{task_id}").status_code == 404
