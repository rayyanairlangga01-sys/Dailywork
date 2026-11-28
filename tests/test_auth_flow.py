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

def test_schedule_csv_import_is_validated_and_atomic():
    email = f"csv-{uuid4().hex[:10]}@example.com"
    register = client.post("/api/auth/register", json={"name": "CSV Tester", "email": email, "password": "password123"})
    assert register.status_code == 200
    login = client.post("/api/auth/login", json={"email": email, "password": "password123"})
    assert login.status_code == 200
    client.cookies.update(login.cookies)

    good_csv = "course,lecturer,weekday,start_time,end_time,room" + chr(10) + "Algebra,Dr A,0,08:00,09:30,R1" + chr(10)
    response = client.post("/api/schedules/import-csv", files={"file": ("classes.csv", good_csv, "text/csv")})
    assert response.status_code == 200, response.text
    assert response.json()["imported"] == 1

    bad_csv = "course,lecturer,weekday,start_time,end_time,room" + chr(10) + "Good,Dr A,1,09:00,10:00,R2" + chr(10) + "Bad,Dr B,9,09:00,10:00,R3" + chr(10)
    response = client.post("/api/schedules/import-csv", files={"file": ("invalid.csv", bad_csv, "text/csv")})
    assert response.status_code == 400
    schedules = client.get("/api/schedules").json()
    assert len(schedules) == 1
    assert schedules[0]["course"] == "Algebra"

def test_logout_invalidates_current_session():
    email = f"logout-{uuid4().hex[:10]}@example.com"
    assert client.post("/api/auth/register", json={"name": "Logout Test", "email": email, "password": "password123"}).status_code == 200
    login = client.post("/api/auth/login", json={"email": email, "password": "password123"})
    assert login.status_code == 200
    token = login.cookies.get("dw_session")
    assert token
    response = client.post("/api/auth/logout", cookies={"dw_session": token})
    assert response.status_code == 200
    assert client.get("/api/auth/me", cookies={"dw_session": token}).status_code == 401

def test_password_change_invalidates_old_session_and_allows_new_login():
    email = f"password-{uuid4().hex[:10]}@example.com"
    assert client.post("/api/auth/register", json={"name": "Password Tester", "email": email, "password": "password123"}).status_code == 200
    login = client.post("/api/auth/login", json={"email": email, "password": "password123"})
    old_token = login.cookies.get("dw_session")
    assert old_token
    changed = client.post("/api/auth/password/change", cookies={"dw_session": old_token},
                          json={"current_password": "password123", "new_password": "newpassword456"})
    assert changed.status_code == 200, changed.text
    assert client.get("/api/auth/me", cookies={"dw_session": old_token}).status_code == 401
    assert client.post("/api/auth/login", json={"email": email, "password": "password123"}).status_code == 401
    fresh = client.post("/api/auth/login", json={"email": email, "password": "newpassword456"})
    assert fresh.status_code == 200
    assert client.get("/api/auth/me", cookies=fresh.cookies).status_code == 200

def test_password_reset_request_and_token_are_single_use(monkeypatch):
    from app.config import settings
    from app.routers import auth as auth_router
    email = f"reset-{uuid4().hex[:10]}@example.com"
    assert client.post("/api/auth/register", json={"name": "Reset Tester", "email": email, "password": "password123"}).status_code == 200
    login = client.post("/api/auth/login", json={"email": email, "password": "password123"})
    old_token = login.cookies.get("dw_session")
    sent = {}
    send_calls = []
    monkeypatch.setattr(settings, "smtp_host", "smtp.test")
    monkeypatch.setattr(settings, "smtp_from", "noreply@example.com")
    monkeypatch.setattr(auth_router, "send_password_reset_email", lambda to, token: (send_calls.append(token), sent.update({"to": to, "token": token}), True)[-1])
    request = client.post("/api/auth/password/reset-request", json={"email": email})
    assert request.status_code == 200
    assert "If the account exists" in request.json()["message"]
    assert sent["to"] == email
    client.post("/api/auth/password/reset-request", json={"email": email})
    assert len(send_calls) == 1  # per-account cooldown suppresses email spam
    reset = client.post("/api/auth/password/reset", json={"token": sent["token"], "new_password": "newpassword789"})
    assert reset.status_code == 200
    assert client.get("/api/auth/me", cookies={"dw_session": old_token}).status_code == 401
    assert client.post("/api/auth/password/reset", json={"token": sent["token"], "new_password": "anotherpassword"}).status_code == 400
    assert client.post("/api/auth/login", json={"email": email, "password": "newpassword789"}).status_code == 200

def test_password_change_invalidates_outstanding_password_reset_link(monkeypatch):
    from app.config import settings
    from app.routers import auth as auth_router

    email = f"reset-change-{uuid4().hex[:10]}@example.com"
    password = "password123"
    assert client.post("/api/auth/register", json={
        "name": "Reset Change Tester", "email": email, "password": password
    }).status_code == 200
    login = client.post("/api/auth/login", json={"email": email, "password": password})
    session = login.cookies.get("dw_session")
    sent = {}
    monkeypatch.setattr(settings, "smtp_host", "smtp.test")
    monkeypatch.setattr(settings, "smtp_from", "noreply@example.com")
    monkeypatch.setattr(auth_router, "send_password_reset_email",
                        lambda to, token: (sent.update({"token": token}) or True))
    requested = client.post("/api/auth/password/reset-request", json={"email": email})
    assert requested.status_code == 200
    assert sent.get("token")

    changed = client.post("/api/auth/password/change", cookies={"dw_session": session},
                          json={"current_password": password, "new_password": "changed-password456"})
    assert changed.status_code == 200
    stale_reset = client.post("/api/auth/password/reset", json={
        "token": sent["token"], "new_password": "attacker-password789"
    })
    assert stale_reset.status_code == 400
    assert client.post("/api/auth/login", json={
        "email": email, "password": "changed-password456"
    }).status_code == 200


def test_password_reset_request_does_not_reveal_unknown_email():
    response = client.post("/api/auth/password/reset-request", json={"email": "missing@example.com"})
    assert response.status_code == 200
    assert response.json() == {"ok": True, "message": "If the account exists, a reset link will be sent."}


def test_account_deletion_requires_password_and_removes_user_data():
    email = f"delete-{uuid4().hex[:10]}@example.com"
    assert client.post("/api/auth/register", json={"name": "Delete Tester", "email": email, "password": "password123"}).status_code == 200
    login = client.post("/api/auth/login", json={"email": email, "password": "password123"})
    session = login.cookies.get("dw_session")
    assert session
    task = client.post("/api/tasks", cookies={"dw_session": session}, json={"title": "To delete"})
    note = client.post("/api/study/notes", cookies={"dw_session": session}, json={"title": "Private note", "content": "data"})
    assert task.status_code == 200 and note.status_code == 200
    rejected = client.request("DELETE", "/api/auth/account", cookies={"dw_session": session}, json={"password": "wrong-password"})
    assert rejected.status_code == 400
    assert client.get("/api/auth/me", cookies={"dw_session": session}).status_code == 200
    deleted = client.request("DELETE", "/api/auth/account", cookies={"dw_session": session}, json={"password": "password123"})
    assert deleted.status_code == 200
    assert client.get("/api/auth/me", cookies={"dw_session": session}).status_code == 401
    assert client.post("/api/auth/login", json={"email": email, "password": "password123"}).status_code == 401


def test_admin_endpoints_require_admin_and_return_system_summary(monkeypatch):
    from app.config import settings
    from app.db import SessionLocal
    from scripts.bootstrap_admin import bootstrap_admin

    admin_email = f"root-{uuid4().hex[:10]}@example.com"
    monkeypatch.setattr(settings, "admin_email", admin_email)
    admin_password = "admin-password12345"
    admin_register = client.post("/api/auth/register", json={"name": "Root Admin", "email": admin_email, "password": admin_password})
    assert admin_register.status_code == 200
    unprivileged_login = client.post("/api/auth/login", json={"email": admin_email, "password": admin_password})
    assert unprivileged_login.status_code == 200
    unprivileged_cookie = unprivileged_login.cookies.get("dw_session")
    assert client.get("/api/admin/stats", cookies={"dw_session": unprivileged_cookie}).status_code == 403

    with SessionLocal() as db:
        bootstrap_admin(db, admin_email, "Root Admin", admin_password)
    admin_login = client.post("/api/auth/login", json={"email": admin_email, "password": admin_password})
    assert admin_login.status_code == 200
    admin_cookie = admin_login.cookies.get("dw_session")
    assert client.get("/api/admin/stats", cookies={"dw_session": admin_cookie}).status_code == 200
    stats = client.get("/api/admin/stats", cookies={"dw_session": admin_cookie}).json()
    assert {"users", "admins", "tasks", "completed_tasks", "pending_tasks", "schedules", "notes", "study_plans"} <= stats.keys()
    users = client.get("/api/admin/users", cookies={"dw_session": admin_cookie})
    assert users.status_code == 200
    assert any(item["email"] == admin_email and item["admin"] for item in users.json())

    normal_email = f"nonadmin-{uuid4().hex[:10]}@example.com"
    assert client.post("/api/auth/register", json={"name": "Regular User", "email": normal_email, "password": "regular-password123"}).status_code == 200
    normal_login = client.post("/api/auth/login", json={"email": normal_email, "password": "regular-password123"})
    normal_cookie = normal_login.cookies.get("dw_session")
    assert client.get("/api/admin/stats", cookies={"dw_session": normal_cookie}).status_code == 403
    assert client.get("/api/admin/users", cookies={"dw_session": normal_cookie}).status_code == 403


def test_suspended_account_cannot_login():
    from app.models import User
    email = f"suspended-{uuid4().hex[:10]}@example.com"
    assert client.post("/api/auth/register", json={"name": "Suspended", "email": email, "password": "password123"}).status_code == 200
    from app.db import SessionLocal
    with SessionLocal() as db:
        target = db.query(User).filter_by(email=email).first()
        target.is_active = False
        db.commit()
    response = client.post("/api/auth/login", json={"email": email.upper(), "password": "password123"})
    assert response.status_code == 403
    assert "dw_session" not in response.cookies


def test_schedule_note_and_study_plan_ownership_is_enforced():
    suffix = uuid4().hex[:10]
    email_a = f"owner-{suffix}@example.com"
    email_b = f"attacker-{suffix}@example.com"
    for email in (email_a, email_b):
        assert client.post("/api/auth/register", json={"name": "Owner Test", "email": email, "password": "password123"}).status_code == 200
    login_a = client.post("/api/auth/login", json={"email": email_a, "password": "password123"})
    cookie_a = login_a.cookies.get("dw_session")
    login_b = client.post("/api/auth/login", json={"email": email_b, "password": "password123"})
    cookie_b = login_b.cookies.get("dw_session")
    assert cookie_a and cookie_b

    schedule = client.post("/api/schedules", cookies={"dw_session": cookie_a}, json={
        "course": "Owned Course", "weekday": 1, "start_time": "09:00", "end_time": "10:00"
    })
    note = client.post("/api/study/notes", cookies={"dw_session": cookie_a}, json={
        "title": "Private Note", "content": "secret content"
    })
    plan = client.post("/api/study/plans", cookies={"dw_session": cookie_a}, json={
        "name": "Private Plan", "subjects": ["Math"], "daily_minutes": 30
    })
    assert schedule.status_code == 200, schedule.text
    assert note.status_code == 200, note.text
    assert plan.status_code == 200, plan.text

    schedule_id, note_id, plan_id = schedule.json()["id"], note.json()["id"], plan.json()["id"]
    assert client.put(f"/api/schedules/{schedule_id}", cookies={"dw_session": cookie_b}, json={
        "course": "Stolen", "weekday": 1, "start_time": "09:00", "end_time": "10:00"
    }).status_code == 404
    assert client.delete(f"/api/schedules/{schedule_id}", cookies={"dw_session": cookie_b}).status_code == 404
    assert client.put(f"/api/study/notes/{note_id}", cookies={"dw_session": cookie_b}, json={
        "title": "Stolen", "content": "changed"
    }).status_code == 404
    assert client.delete(f"/api/study/notes/{note_id}", cookies={"dw_session": cookie_b}).status_code == 404
    assert client.delete(f"/api/study/plans/{plan_id}", cookies={"dw_session": cookie_b}).status_code == 404
    assert any(item["id"] == schedule_id for item in client.get("/api/schedules", cookies={"dw_session": cookie_a}).json())
    assert any(item["id"] == note_id for item in client.get("/api/study/notes", cookies={"dw_session": cookie_a}).json())
    assert any(item["id"] == plan_id for item in client.get("/api/study/plans", cookies={"dw_session": cookie_a}).json())


def test_registration_normalizes_email_and_prevents_case_variant_duplicate():
    email = f"Case-{uuid4().hex[:10]}@Example.com"
    first = client.post("/api/auth/register", json={"name": "Case User", "email": email, "password": "password123"})
    assert first.status_code == 200, first.text
    second = client.post("/api/auth/register", json={"name": "Duplicate User", "email": email.upper(), "password": "password123"})
    assert second.status_code == 409
    login = client.post("/api/auth/login", json={"email": email.upper(), "password": "password123"})
    assert login.status_code == 200
    assert login.json()["user"]["email"] == email.lower()


def test_api_origin_guard_and_security_headers():
    from app.config import settings
    original = settings.trusted_origins
    try:
        settings.trusted_origins = ""
        blocked = client.post("/api/auth/logout", headers={"Origin": "https://attacker.example"})
        assert blocked.status_code == 403
        allowed = client.get("/health")
        assert allowed.status_code == 200
        assert allowed.headers.get("x-content-type-options") == "nosniff"
        assert allowed.headers.get("x-frame-options") == "DENY"
        assert allowed.headers.get("content-security-policy")
    finally:
        settings.trusted_origins = original


def test_auth_rate_limit_returns_retry_after():
    from app.main import _rate_hits
    from time import monotonic
    key = ("/api/auth/login", "testclient")
    _rate_hits[key].clear()
    for _ in range(10):
        response = client.post("/api/auth/login", json={"email": "nope@example.com", "password": "invalid-password"})
        assert response.status_code == 401
    limited = client.post("/api/auth/login", json={"email": "nope@example.com", "password": "invalid-password"})
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) >= 1
    _rate_hits[key].clear()


def test_schedule_overlap_is_rejected_and_adjacent_slots_are_allowed():
    email = f"overlap-{uuid4().hex[:10]}@example.com"
    assert client.post("/api/auth/register", json={"name": "Overlap Tester", "email": email, "password": "password123"}).status_code == 200
    login = client.post("/api/auth/login", json={"email": email, "password": "password123"})
    cookie = login.cookies.get("dw_session")
    headers = {"Cookie": f"dw_session={cookie}"}
    base = {"course": "Calculus", "weekday": 2, "start_time": "08:00", "end_time": "09:00"}
    assert client.post("/api/schedules", json=base, headers=headers).status_code == 200
    adjacent = {**base, "course": "Physics", "start_time": "09:00", "end_time": "10:00"}
    assert client.post("/api/schedules", json=adjacent, headers=headers).status_code == 200
    overlap = {**base, "course": "Chemistry", "start_time": "08:30", "end_time": "09:30"}
    response = client.post("/api/schedules", json=overlap, headers=headers)
    assert response.status_code == 409
    assert "bertabrakan" in response.json()["detail"].lower()


def test_schedule_csv_overlap_rejection_is_atomic():
    email = f"csv-overlap-{uuid4().hex[:10]}@example.com"
    assert client.post("/api/auth/register", json={"name": "CSV Overlap", "email": email, "password": "password123"}).status_code == 200
    login = client.post("/api/auth/login", json={"email": email, "password": "password123"})
    cookie = login.cookies.get("dw_session")
    headers = {"Cookie": f"dw_session={cookie}"}
    csv_data = "course,lecturer,weekday,start_time,end_time,room" + chr(10) + "Math,Dr A,3,08:00,09:00,R1" + chr(10) + "Biology,Dr B,3,08:30,09:30,R2" + chr(10)
    response = client.post("/api/schedules/import-csv", files={"file": ("overlap.csv", csv_data, "text/csv")}, headers=headers)
    assert response.status_code == 409
    assert client.get("/api/schedules", headers=headers).json() == []


def test_account_deletion_removes_every_user_owned_record():
    from datetime import datetime, timedelta
    from app.db import SessionLocal
    from app.models import User, Task, Schedule, Note, StudyPlan, PasswordResetToken
    from app.security import hash_reset_token

    email = f"complete-delete-{uuid4().hex[:10]}@example.com"
    password = "complete-delete-password"
    assert client.post("/api/auth/register", json={"name": "Complete Delete", "email": email, "password": password}).status_code == 200
    login = client.post("/api/auth/login", json={"email": email, "password": password})
    cookie = login.cookies.get("dw_session")
    assert cookie
    headers = {"Cookie": f"dw_session={cookie}"}

    task = client.post("/api/tasks", headers=headers, json={"title": "Delete task"})
    schedule = client.post("/api/schedules", headers=headers, json={
        "course": "Delete course", "weekday": 1, "start_time": "08:00", "end_time": "09:00"
    })
    note = client.post("/api/study/notes", headers=headers, json={"title": "Delete note", "content": "private"})
    plan = client.post("/api/study/plans", headers=headers, json={
        "name": "Delete plan", "subjects": ["Math"], "daily_minutes": 30
    })
    assert all(response.status_code == 200 for response in (task, schedule, note, plan))

    with SessionLocal() as db:
        user = db.query(User).filter_by(email=email).one()
        user_id = user.id
        db.add(PasswordResetToken(
            user_id=user_id,
            token_hash=hash_reset_token("test-reset-token-for-account-deletion"),
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        db.commit()

    deleted = client.request("DELETE", "/api/auth/account", headers=headers, json={"password": password})
    assert deleted.status_code == 200, deleted.text
    assert client.get("/api/auth/me", headers=headers).status_code == 401

    with SessionLocal() as db:
        assert db.get(User, user_id) is None
        for model in (Task, Schedule, Note, StudyPlan, PasswordResetToken):
            assert db.query(model).filter_by(user_id=user_id).count() == 0


def test_login_performs_password_verification_for_unknown_email(monkeypatch):
    from app.routers import auth as auth_router
    checked_hashes = []

    def record_verification(password, stored_hash):
        checked_hashes.append(stored_hash)
        return False

    monkeypatch.setattr(auth_router, "verify_password", record_verification)
    response = client.post("/api/auth/login", json={
        "email": f"unknown-{uuid4().hex[:10]}@example.com",
        "password": "password123",
    })
    assert response.status_code == 401
    assert response.json()["detail"] == "Email or password incorrect"
    assert checked_hashes == [auth_router._DUMMY_PASSWORD_HASH]

def test_session_cookie_uses_http_only_lax_and_configured_secure_flag(monkeypatch):
    from app.config import settings

    email = f"cookie-{uuid4().hex[:10]}@example.com"
    registered = client.post("/api/auth/register", json={
        "name": "Cookie Tester", "email": email, "password": "password123"
    })
    assert registered.status_code == 200

    monkeypatch.setattr(settings, "session_cookie_secure", True)
    login = client.post("/api/auth/login", json={"email": email, "password": "password123"})
    assert login.status_code == 200

    cookie_headers = [value for value in login.headers.get_list("set-cookie") if value.startswith("dw_session=")]
    assert len(cookie_headers) == 1
    cookie = cookie_headers[0].lower()
    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=lax" in cookie

def test_production_api_requires_origin_header(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "trusted_origins", "")
    missing = client.post("/api/auth/logout")
    assert missing.status_code == 403
    assert missing.json() == {"detail": "Origin header required"}

    same_origin = client.post("/api/auth/logout", headers={"Origin": "http://testserver"})
    assert same_origin.status_code != 403

def test_study_plan_rejects_overlong_subject():
    email = f"long-subject-{uuid4().hex[:10]}@example.com"
    assert client.post("/api/auth/register", json={
        "name": "Study Plan Tester", "email": email, "password": "password123"
    }).status_code == 200
    login = client.post("/api/auth/login", json={"email": email, "password": "password123"})
    cookie = login.cookies.get("dw_session")
    assert cookie
    response = client.post("/api/study/plans", cookies={"dw_session": cookie}, json={
        "name": "Bounded Plan", "subjects": ["x" * 121], "daily_minutes": 30
    })
    assert response.status_code == 422



def test_registration_returns_conflict_when_email_is_claimed_during_commit(monkeypatch):
    from sqlalchemy.exc import IntegrityError
    from app.db import SessionLocal, get_db
    from app.models import User
    from app.routers import auth as auth_router

    email = f"registration-race-{uuid4().hex[:10]}@example.com"
    db = SessionLocal()
    original_commit = db.commit

    def competing_registration():
        # Simulate another request winning the unique-email insert after this
        # request's preflight lookup but before its commit completes.
        with SessionLocal() as competing_db:
            competing_db.add(User(
                name="First registrant",
                email=email,
                password_hash=auth_router.hash_password("password123"),
            ))
            competing_db.commit()
        raise IntegrityError("INSERT users", {}, Exception("unique constraint"))

    monkeypatch.setattr(db, "commit", competing_registration)

    def override_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_db
    try:
        response = TestClient(app).post("/api/auth/register", json={
            "name": "Second registrant", "email": email, "password": "password123"
        })
        assert response.status_code == 409
        assert response.json()["detail"] == "Email already registered"
    finally:
        app.dependency_overrides.pop(get_db, None)
        db.close()
