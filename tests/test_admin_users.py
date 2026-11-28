from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.deps import admin_user
from app.models import User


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
    app.dependency_overrides[admin_user] = lambda: (_ for _ in ()).throw(Exception("not expected"))
    app.dependency_overrides.clear()
    client = TestClient(app)
    response = client.get("/api/admin/users/search")
    assert response.status_code == 401
