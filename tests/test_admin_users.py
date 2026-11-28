from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.deps import admin_user
from app.models import User, AdminAuditLog


def test_admin_user_search_is_filtered_and_paginated():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    db.add_all([
        User(name="Rayyan", email="rayyan@example.test", password_hash="hash", is_admin=True),
        User(name="Cipung", email="cipung@example.test", password_hash="hash", is_admin=False),
        User(name="Ayu", email="ayu@example.test", password_hash="hash", is_admin=False),
    ])
    db.commit()

    def override_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[admin_user] = lambda: db.query(User).filter(User.is_admin.is_(True)).first()
    client = TestClient(app)
    try:
        response = client.get("/api/admin/users/search?q=cipung")
        assert response.status_code == 200
        result = response.json()
        assert result["total"] == 1
        assert result["items"][0]["email"] == "cipung@example.test"
        literal_wildcard = client.get("/api/admin/users/search?q=%25")
        assert literal_wildcard.status_code == 200
        assert literal_wildcard.json()["total"] == 0

        page = client.get("/api/admin/users/search?limit=1&offset=1")
        assert page.status_code == 200
        assert page.json()["limit"] == 1
        assert page.json()["offset"] == 1
        assert len(page.json()["items"]) == 1
        assert page.json()["total"] == 3
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def test_admin_user_search_requires_admin():
    client = TestClient(app)
    response = client.get("/api/admin/users/search")
    assert response.status_code == 401
    assert client.get("/api/admin/audit-log").status_code == 401
    assert client.get("/api/admin/system").status_code == 401


def test_admin_can_promote_and_demote_user_and_revoke_sessions(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    actor = User(name="Admin", email="admin@example.test", password_hash="hash", is_admin=True)
    target = User(name="Student", email="student@example.test", password_hash="hash", is_admin=False, token_version=2)
    db.add_all([actor, target])
    db.commit()

    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[admin_user] = lambda: actor
    from app.config import settings
    monkeypatch.setattr(settings, "admin_email", "admin@example.test")
    monkeypatch.setattr(settings, "owner_email", "")
    client = TestClient(app)
    try:
        promoted = client.patch(f"/api/admin/users/{target.id}/role", json={"is_admin": True})
        assert promoted.status_code == 200
        assert promoted.json()["changed"] is True
        assert target.is_admin is True
        assert target.token_version == 3

        demoted = client.patch(f"/api/admin/users/{target.id}/role", json={"is_admin": False})
        assert demoted.status_code == 200
        assert target.is_admin is False
        assert target.token_version == 4
        audit = db.query(AdminAuditLog).order_by(AdminAuditLog.id).all()
        assert len(audit) == 2
        assert all(row.actor_user_id == actor.id and row.target_user_id == target.id for row in audit)
        assert [row.action for row in audit] == ["role_changed", "role_changed"]
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def test_admin_role_endpoint_blocks_self_and_configured_admin_demotion():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    actor = User(name="Admin", email="admin@example.test", password_hash="hash", is_admin=True)
    other = User(name="Other admin", email="protected@example.test", password_hash="hash", is_admin=True)
    db.add_all([actor, other])
    db.commit()
    from app.config import settings
    old_admin_email, old_owner_email = settings.admin_email, settings.owner_email
    settings.admin_email = " ADMIN@example.test "
    settings.owner_email = "  PROTECTED@example.test  "
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[admin_user] = lambda: actor
    client = TestClient(app)
    try:
        self_change = client.patch(f"/api/admin/users/{actor.id}/role", json={"is_admin": False})
        assert self_change.status_code == 400
        protected_change = client.patch(f"/api/admin/users/{other.id}/role", json={"is_admin": False})
        assert protected_change.status_code == 403
    finally:
        app.dependency_overrides.clear()
        settings.admin_email, settings.owner_email = old_admin_email, old_owner_email
        db.close()
        engine.dispose()


def test_admin_can_suspend_and_reactivate_user_and_revoke_sessions():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    actor = User(name="Admin", email="admin@example.test", password_hash="hash", is_admin=True)
    target = User(name="Student", email="student@example.test", password_hash="hash", is_active=True, token_version=1)
    db.add_all([actor, target]); db.commit()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[admin_user] = lambda: actor
    from app.config import settings
    old_admin_email, old_owner_email = settings.admin_email, settings.owner_email
    settings.admin_email, settings.owner_email = "admin@example.test", ""
    client = TestClient(app)
    try:
        suspended = client.patch(f"/api/admin/users/{target.id}/status", json={"is_active": False})
        assert suspended.status_code == 200 and suspended.json()["changed"]
        assert target.is_active is False and target.token_version == 2
        reactivated = client.patch(f"/api/admin/users/{target.id}/status", json={"is_active": True})
        assert reactivated.status_code == 200 and target.is_active is True and target.token_version == 3
        status_audit = db.query(AdminAuditLog).filter(AdminAuditLog.action == "account_status").all()
        assert len(status_audit) == 2
        assert all(entry.actor_user_id == actor.id and entry.target_user_id == target.id for entry in status_audit)
    finally:
        app.dependency_overrides.clear()
        settings.admin_email, settings.owner_email = old_admin_email, old_owner_email
        db.close(); engine.dispose()


def test_admin_cannot_suspend_self_or_configured_admin():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    actor = User(name="Admin", email="admin@example.test", password_hash="hash", is_admin=True)
    protected = User(name="Owner", email="owner@example.test", password_hash="hash", is_admin=True)
    db.add_all([actor, protected]); db.commit()
    from app.config import settings
    old_admin_email, old_owner_email = settings.admin_email, settings.owner_email
    settings.admin_email, settings.owner_email = " ADMIN@example.test ", " OWNER@example.test "
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[admin_user] = lambda: actor
    client = TestClient(app)
    try:
        assert client.patch(f"/api/admin/users/{actor.id}/status", json={"is_active": False}).status_code == 400
        assert client.patch(f"/api/admin/users/{protected.id}/status", json={"is_active": False}).status_code == 403
    finally:
        app.dependency_overrides.clear()
        settings.admin_email, settings.owner_email = old_admin_email, old_owner_email
        db.close(); engine.dispose()


def test_admin_system_monitor_and_audit_log_endpoints():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    actor = User(name="Admin", email="admin@example.test", password_hash="hash", is_admin=True)
    active = User(name="Active", email="active@example.test", password_hash="hash", is_active=True)
    suspended = User(name="Suspended", email="suspended@example.test", password_hash="hash", is_active=False)
    db.add_all([actor, active, suspended])
    db.commit()
    db.add(AdminAuditLog(actor_user_id=actor.id, target_user_id=suspended.id, action="account_status", detail="is_active=False"))
    db.commit()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[admin_user] = lambda: actor
    client = TestClient(app)
    try:
        monitor = client.get("/api/admin/system")
        assert monitor.status_code == 200
        data = monitor.json()
        assert data["status"] == "operational"
        assert data["database"] == "ok"
        assert data["users_active"] == 2
        assert data["users_suspended"] == 1
        assert data["audit_events"] == 1
        log = client.get("/api/admin/audit-log?limit=10")
        assert log.status_code == 200
        assert log.json()["total"] == 1
        assert log.json()["items"][0]["action"] == "account_status"
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()


def test_admin_system_monitor_reports_degraded_database():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    actor = User(name="Admin", email="admin@example.test", password_hash="hash", is_admin=True)
    db.add(actor); db.commit()
    original_execute = db.execute
    def broken_execute(*args, **kwargs):
        raise RuntimeError("database unavailable")
    db.execute = broken_execute
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[admin_user] = lambda: actor
    client = TestClient(app)
    try:
        response = client.get("/api/admin/system")
        assert response.status_code == 200
        assert response.json()["status"] == "degraded"
        assert response.json()["database"] == "unavailable"
        assert "users_total" not in response.json()
    finally:
        db.execute = original_execute
        app.dependency_overrides.clear()
        db.close(); engine.dispose()



def test_developer_access_normalizes_configured_owner_email(monkeypatch):
    import pytest
    from fastapi import HTTPException
    from app.config import settings
    from app.deps import developer_user

    monkeypatch.setattr(settings, "owner_email", "  OWNER@EXAMPLE.TEST  ")
    owner = User(name="Owner", email="owner@example.test", password_hash="hash")

    assert developer_user(owner) is owner

    non_owner = User(name="Other", email="other@example.test", password_hash="hash")
    with pytest.raises(HTTPException) as exc:
        developer_user(non_owner)
    assert exc.value.status_code == 403
