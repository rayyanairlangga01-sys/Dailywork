import pytest

from app.config import settings
from app.main import validate_production_settings


def configure_production(monkeypatch, trusted_origins=""):
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "secret_key", "s" * 48)
    monkeypatch.setattr(settings, "session_cookie_secure", True)
    monkeypatch.setattr(settings, "admin_email", "admin@example.com")
    monkeypatch.setattr(settings, "trusted_origins", trusted_origins)
    monkeypatch.setattr(settings, "smtp_host", "")
    monkeypatch.setattr(settings, "smtp_username", "")
    monkeypatch.setattr(settings, "smtp_password", "")
    monkeypatch.setattr(settings, "smtp_from", "")


def test_production_accepts_https_trusted_origins(monkeypatch):
    configure_production(monkeypatch, "https://dailywork.example, https://app.dailywork.example:8443")
    validate_production_settings()


@pytest.mark.parametrize("origin", [
    "http://dailywork.example",
    "*",
    "https://dailywork.example/path",
    "https://user:pass@dailywork.example",
    "https://dailywork.example?next=/admin",
    "https://dailywork.example:99999",
])
def test_production_rejects_unsafe_trusted_origins(monkeypatch, origin):
    configure_production(monkeypatch, origin)
    with pytest.raises(RuntimeError, match="TRUSTED_ORIGINS"):
        validate_production_settings()


def test_production_allows_empty_trusted_origins_for_same_origin_only(monkeypatch):
    configure_production(monkeypatch)
    validate_production_settings()
