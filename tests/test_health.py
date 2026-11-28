from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health():
    assert client.get("/health").json()["status"] == "healthy"

def test_readiness():
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "ok"}

def test_security_headers_are_present():
    response = client.get("/health")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]

def test_api_rejects_cross_origin_mutations():
    response = client.post("/api/auth/register", headers={"Origin": "https://malicious.example"},
                           json={"name": "Tester", "email": "tester@example.com", "password": "password123"})
    assert response.status_code == 403

def test_production_rejects_mutating_requests_without_origin(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "environment", "production")
    response = client.post("/api/auth/logout")
    assert response.status_code == 403
    assert response.json()["detail"] == "Origin header required"

def test_same_origin_mutation_is_allowed(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "environment", "production")
    response = client.post("/api/auth/logout", headers={"Origin": "http://testserver"})
    assert response.status_code == 200

def test_production_mail_configuration_requires_secure_public_url(monkeypatch):
    from app.config import settings
    from app.main import validate_production_settings
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(settings, "secret_key", "x" * 48)
    monkeypatch.setattr(settings, "session_cookie_secure", True)
    monkeypatch.setattr(settings, "admin_email", "admin@example.com")
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_from", "noreply@example.com")
    monkeypatch.setattr(settings, "smtp_starttls", True)
    monkeypatch.setattr(settings, "public_app_url", "http://example.com")
    import pytest
    with pytest.raises(RuntimeError, match="HTTPS PUBLIC_APP_URL"):
        validate_production_settings()
    monkeypatch.setattr(settings, "public_app_url", "https://example.com")
    validate_production_settings()


def test_reset_token_page_disables_caching_and_referrers():
    response = client.get("/?reset_token=example-secret-token")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["referrer-policy"] == "no-referrer"


def test_privacy_policy_is_publicly_accessible():
    response = client.get("/privacy")
    assert response.status_code == 200
    assert "Kebijakan Privasi" in response.text
    assert "[ISI EMAIL KONTAK]" in response.text


def test_service_worker_is_served_with_root_scope_permission():
    response = client.get("/sw.js")
    assert response.status_code == 200
    assert response.headers["service-worker-allowed"] == "/"
    assert "dailywork-shell-v3" in response.text
    assert "/static/date-utils.js" in response.text


def test_pwa_manifest_declares_root_scope():
    import json
    response = client.get("/static/manifest.json")
    assert response.status_code == 200
    manifest = response.json()
    assert manifest["scope"] == "/"
    assert manifest["start_url"] == "/"

    
def test_security_headers_are_present_on_origin_rejection():
    response = client.post(
        "/api/auth/register",
        headers={"Origin": "https://malicious.example"},
        json={"name": "Tester", "email": "blocked@example.com", "password": "password123"},
    )
    assert response.status_code == 403
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]


def test_security_headers_are_present_on_rate_limit_rejection(monkeypatch):
    import app.main as main_module

    key = ("/api/auth/login", "testclient")
    main_module._rate_hits.pop(key, None)
    monkeypatch.setitem(main_module._RATE_LIMITS, "/api/auth/login", (1, 60))
    payload = {"email": "missing@example.com", "password": "incorrect-password"}
    first = client.post("/api/auth/login", json=payload)
    assert first.status_code in (400, 401)
    blocked = client.post("/api/auth/login", json=payload)
    assert blocked.status_code == 429
    assert blocked.headers["retry-after"]
    assert blocked.headers["x-frame-options"] == "DENY"
    assert blocked.headers["x-content-type-options"] == "nosniff"
    main_module._rate_hits.pop(key, None)
