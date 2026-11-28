from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from urllib.parse import urlsplit
from time import monotonic
from collections import defaultdict, deque
from app.db import engine
from app.config import settings
from app.routers import auth, tasks, schedules, assistant, documents, admin, study

def validate_production_settings():
    if settings.environment.lower() != "production":
        return
    if settings.secret_key == "unsafe-dev-key-change-me" or len(settings.secret_key) < 32:
        raise RuntimeError("Production requires a SECRET_KEY of at least 32 characters.")
    if not settings.session_cookie_secure:
        raise RuntimeError("Production requires SESSION_COOKIE_SECURE=true.")
    if not settings.admin_email:
        raise RuntimeError("Production requires ADMIN_EMAIL to be configured.")
    for configured_origin in settings.trusted_origins.split(","):
        origin = configured_origin.strip()
        if not origin:
            continue
        parsed = urlsplit(origin)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
                or parsed.path not in {"", "/"} or parsed.query or parsed.fragment):
            raise RuntimeError("Production TRUSTED_ORIGINS entries must be HTTPS origins without paths, credentials, queries, or fragments.")
        try:
            parsed.port  # Validate that any explicit port is numeric and in range.
        except ValueError as exc:
            raise RuntimeError("Production TRUSTED_ORIGINS contains an invalid port.") from exc
    smtp_configured = any((settings.smtp_host, settings.smtp_username, settings.smtp_password, settings.smtp_from))
    if smtp_configured:
        if not settings.smtp_host or not settings.smtp_from:
            raise RuntimeError("Password reset email requires SMTP_HOST and SMTP_FROM.")
        if not settings.public_app_url.startswith("https://"):
            raise RuntimeError("Production password reset links require HTTPS PUBLIC_APP_URL.")
        if not settings.smtp_starttls:
            raise RuntimeError("Production SMTP must use STARTTLS.")

validate_production_settings()
app = FastAPI(title="Daily work", version="1.1.0", description="Student productivity application",
               docs_url=None if settings.environment.lower() == "production" else "/docs",
               redoc_url=None if settings.environment.lower() == "production" else "/redoc")
for r in (auth.router, tasks.router, schedules.router, assistant.router, documents.router, admin.router, study.router):
    app.include_router(r)

# Lightweight per-process abuse controls. For multiple workers, use a shared Redis limiter.
_rate_hits = defaultdict(deque)
_RATE_LIMITS = {"/api/auth/login": (10, 60), "/api/auth/register": (5, 3600), "/api/auth/password/reset-request": (5, 3600), "/api/auth/password/reset": (10, 3600), "/api/assistant/ask": (12, 60)}
_rate_cleanup_counter = 0


def _apply_security_headers(response, request):
    """Apply browser security headers to successful and middleware-rejected responses."""
    if "reset_token" in request.query_params:
        response.headers.setdefault("Cache-Control", "no-store")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'")
    if settings.environment.lower() == "production":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response

def _prune_rate_hits(now):
    """Drop expired limiter buckets to prevent unbounded per-process growth."""
    for key, hits in list(_rate_hits.items()):
        limit = _RATE_LIMITS.get(key[0])
        if not limit:
            _rate_hits.pop(key, None)
            continue
        _, window = limit
        while hits and now - hits[0] > window:
            hits.popleft()
        if not hits:
            _rate_hits.pop(key, None)

static = Path(__file__).resolve().parent.parent / "web"
app.mount("/static", StaticFiles(directory=static), name="static")

@app.middleware("http")
async def security_and_limits(request: Request, call_next):
    path = request.url.path
    origin = request.headers.get("origin")
    if path.startswith("/api/") and request.method not in {"GET", "HEAD", "OPTIONS"}:
        if settings.environment.lower() == "production" and not origin:
            return _apply_security_headers(JSONResponse({"detail": "Origin header required"}, status_code=403), request)
        if origin:
            expected = f"{request.url.scheme}://{request.headers.get('host', '')}"
            trusted = {item.strip().rstrip("/") for item in settings.trusted_origins.split(",") if item.strip()}
            if origin.rstrip("/") not in trusted and origin.rstrip("/") != expected.rstrip("/"):
                return _apply_security_headers(JSONResponse({"detail": "Cross-origin request blocked"}, status_code=403), request)
    limit = _RATE_LIMITS.get(path)
    if limit:
        global _rate_cleanup_counter
        _rate_cleanup_counter += 1
        if _rate_cleanup_counter >= 256:
            _prune_rate_hits(monotonic())
            _rate_cleanup_counter = 0
        maximum, window = limit
        key = (path, request.client.host if request.client else "unknown")
        now = monotonic()
        hits = _rate_hits[key]
        while hits and now - hits[0] > window:
            hits.popleft()
        if len(hits) >= maximum:
            rejected = JSONResponse({"detail": "Too many requests. Please try again later."}, status_code=429,
                                    headers={"Retry-After": str(max(1, int(window - (now-hits[0]))))})
            return _apply_security_headers(rejected, request)
        hits.append(now)
    response = await call_next(request)
    return _apply_security_headers(response, request)

@app.get("/", include_in_schema=False)
def home():
    return FileResponse(static / "index.html")

@app.get("/sw.js", include_in_schema=False)
def service_worker():
    return FileResponse(static / "sw.js", media_type="application/javascript", headers={"Service-Worker-Allowed": "/"})

@app.get("/privacy", include_in_schema=False)
def privacy():
    return FileResponse(static / "privacy.html")

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.get("/ready")
def readiness():
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql("SELECT 1")
        return {"status": "ready", "database": "ok"}
    except Exception:
        return JSONResponse({"status": "not_ready", "database": "unavailable"}, status_code=503)
