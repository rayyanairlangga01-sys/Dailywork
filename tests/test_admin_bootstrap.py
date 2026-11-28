from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
import pytest

from app.db import Base
from app.models import User
from app.config import settings
from app.security import verify_password
from scripts.bootstrap_admin import bootstrap_admin


@pytest.fixture
def db_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_bootstrap_creates_configured_admin(db_session, monkeypatch):
    monkeypatch.setattr(settings, "admin_email", "admin@example.test")
    admin = bootstrap_admin(db_session, "ADMIN@example.test", "Cipungganteng", "test-password-long")
    assert admin.email == "admin@example.test"
    assert admin.name == "Cipungganteng"
    assert admin.is_admin is True
    assert verify_password("test-password-long", admin.password_hash)


def test_bootstrap_promotes_existing_and_revokes_sessions(db_session, monkeypatch):
    monkeypatch.setattr(settings, "admin_email", "admin@example.test")
    user = User(email="admin@example.test", name="Old name", password_hash="placeholder", is_admin=False, token_version=4)
    db_session.add(user)
    db_session.commit()
    admin = bootstrap_admin(db_session, "admin@example.test", "Cipungganteng", "replacement-password")
    assert admin.is_admin is True
    assert admin.name == "Cipungganteng"
    assert admin.token_version == 5
    assert verify_password("replacement-password", admin.password_hash)


@pytest.mark.parametrize("email,password", [
    ("someone@example.test", "long-password-123"),
    ("admin@example.test", "short"),
])
def test_bootstrap_rejects_mismatch_or_weak_password(db_session, monkeypatch, email, password):
    monkeypatch.setattr(settings, "admin_email", "admin@example.test")
    with pytest.raises(ValueError):
        bootstrap_admin(db_session, email, "Cipungganteng", password)
    assert db_session.query(User).count() == 0


def test_bootstrap_requires_configured_admin_email(db_session, monkeypatch):
    monkeypatch.setattr(settings, "admin_email", "")
    with pytest.raises(ValueError, match="Set ADMIN_EMAIL"):
        bootstrap_admin(db_session, "admin@example.test", "Cipungganteng", "long-password-123")



def test_bootstrap_reactivates_suspended_configured_admin(db_session, monkeypatch):
    monkeypatch.setattr(settings, "admin_email", "admin@example.test")
    user = User(
        email="admin@example.test",
        name="Suspended admin",
        password_hash="placeholder",
        is_admin=True,
        is_active=False,
        token_version=9,
    )
    db_session.add(user)
    db_session.commit()

    admin = bootstrap_admin(
        db_session, "admin@example.test", "Cipungganteng", "replacement-password"
    )

    assert admin.is_admin is True
    assert admin.is_active is True
    assert admin.token_version == 10
    assert verify_password("replacement-password", admin.password_hash)
