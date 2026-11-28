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
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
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
