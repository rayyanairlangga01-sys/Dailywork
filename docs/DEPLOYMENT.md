# Deployment and operations

## Local development
1. Install Python 3.11 or 3.12.
2. Create and activate a virtual environment.
3. Install `pip install -r requirements.txt`.
4. Copy `.env.example` to `.env` and set a unique secret.
5. Start `uvicorn app.main:app --reload`.
6. Browse the app at `http://127.0.0.1:8000`; development API docs: `/docs`.

## Docker Compose (persistent local / single-host deployment)
1. Install Docker Engine and Compose.
2. Copy `.env.example` to `.env`.
3. Set `SECRET_KEY` using `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
4. For an internet-facing setup set `ENVIRONMENT=production`, `SESSION_COOKIE_SECURE=true`, a real `ADMIN_EMAIL`, and `TRUSTED_ORIGINS=https://your-domain.example`. Never use placeholder secrets.
5. Start: `docker compose up --build -d`. The container runs `alembic upgrade head` before starting the server.
6. Verify: `docker compose ps` and `curl http://127.0.0.1:8000/ready`.
7. Logs: `docker compose logs -f dailywork`.

The compose configuration binds to `127.0.0.1` by default and mounts the named volume only at `/app/data`, not over application source. Configure TLS with a reverse proxy (Caddy, Nginx, or a managed edge) and keep the backend port private. If your public URL is different from the request's detected origin, list the exact origin in `TRUSTED_ORIGINS` (comma-separated; no paths).

### Environment
- `ENVIRONMENT`: development or production.
- `SECRET_KEY`: random secret, at least 32 characters for production.
- `SESSION_COOKIE_SECURE`: true in production HTTPS.
- `ADMIN_EMAIL`: email granted admin access at registration.
- `OWNER_EMAIL`: developer diagnostics owner.
- `TRUSTED_ORIGINS`: allowed frontend origin(s) behind proxies.
- `DATABASE_URL`: SQLite locally or PostgreSQL using `postgresql+psycopg://...`.
- `UPLOAD_DIR`: persistent upload directory; temporary document extraction files are deleted after processing.
- `AI_BASE_URL`, `AI_API_KEY`, `AI_MODEL`: optional compatible AI endpoint.

## PostgreSQL
PostgreSQL support is included. Create a database and use a provider connection URL, preferably with TLS. Example:
`DATABASE_URL=postgresql+psycopg://user:password@host:5432/dailywork`.
Do not put a live database URL in git. Schema changes are versioned with Alembic. Review migration files and test them against a backup before upgrading production. For databases created by an earlier Dailywork release before Alembic was introduced, back up first and verify the existing schema, then run `docker compose run --rm dailywork alembic stamp 0001_initial` to mark the baseline without recreating tables; do not run `upgrade` on an unstamped existing database, as it will attempt to create the baseline tables.

## Hosting platforms
On a Docker-compatible host, use the Dockerfile and set the environment variables. If the platform manages HTTPS and routes to the container, set `SESSION_COOKIE_SECURE=true` and configure `TRUSTED_ORIGINS` with your exact HTTPS domain. Use a persistent disk for uploads/data or managed PostgreSQL. The app needs an outbound connection only for configured AI provider integrations.

## Checks / health
- `/health`: process liveness.
- `/ready`: database readiness (returns 503 if DB cannot be reached).
- Container health check uses `/ready`.

## Backup and restore
Back up your database and any persistent user data on a schedule; test restores. For SQLite, stop writes or use SQLite's backup mechanism before copying. For PostgreSQL, use provider snapshots or `pg_dump`. Keep backups encrypted and access-controlled.

## Release checklist
- [ ] Real domain and HTTPS configured.
- [ ] Production secret generated and not committed.
- [ ] Secure cookies enabled.
- [ ] Admin email and trusted origins set.
- [ ] Database is persistent and backups/restores tested.
- [ ] Health/readiness checked.
- [ ] CI green on supported Python versions and JS syntax.
- [ ] Provider credentials and billing/rate limits checked if AI enabled.
- [ ] Upload policies and privacy notice reviewed.
- [ ] Security review completed.

**Deployment is not complete until a hosting account, domain, production secrets, and a persistent database are configured.**
