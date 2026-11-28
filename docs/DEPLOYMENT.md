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
4. Set `ADMIN_NAME=Cipungganteng` (or your chosen display name) and `ADMIN_EMAIL` to the admin account's email. After migrations, securely bootstrap the account with `docker compose exec dailywork python scripts/bootstrap_admin.py`; it prompts for a password without echoing it. The script only creates/promotes the account matching `ADMIN_EMAIL`, requires 12+ characters, and revokes existing sessions when resetting credentials. Never store the password in Git or `.env`.
5. For an internet-facing setup set `ENVIRONMENT=production`, `SESSION_COOKIE_SECURE=true`, a real `ADMIN_EMAIL`, and `TRUSTED_ORIGINS=https://your-domain.example`. Never use placeholder secrets.
6. Configure SMTP credentials and `PUBLIC_APP_URL=https://your-domain.example` to enable password reset emails.
7. Start: `docker compose up --build -d`. The container runs `alembic upgrade head` before starting the server.
8. Verify: `docker compose ps` and `curl http://127.0.0.1:8000/ready`.
9. Logs: `docker compose logs -f dailywork`.

The compose configuration binds to `127.0.0.1` by default and mounts the named volume only at `/app/data`, not over application source. Configure TLS with a reverse proxy (Caddy, Nginx, or a managed edge) and keep the backend port private. If your public URL is different from the request's detected origin, list the exact origin in `TRUSTED_ORIGINS` (comma-separated; no paths).

### Environment
- `ENVIRONMENT`: development or production.
- `SECRET_KEY`: random secret, at least 32 characters for production.
- `SESSION_COOKIE_SECURE`: true in production HTTPS.
- `ADMIN_EMAIL`: configured administrator account email; bootstrap tool enforces this email.
- `ADMIN_NAME`: administrator display name (defaults to Cipungganteng).
- `OWNER_EMAIL`: developer diagnostics owner.
- `TRUSTED_ORIGINS`: allowed frontend origin(s) behind proxies.
- `DATABASE_URL`: SQLite locally or PostgreSQL using `postgresql+psycopg://...`.
- `UPLOAD_DIR`: persistent upload directory; temporary document extraction files are deleted after processing.
- `AI_BASE_URL`, `AI_API_KEY`, `AI_MODEL`: optional compatible AI endpoint.
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_STARTTLS`: SMTP settings for account password recovery.
- `PUBLIC_APP_URL`: public base URL used to create password reset links; set it to the HTTPS site origin in production.

## PostgreSQL
PostgreSQL support is included. Create a database and use a provider connection URL, preferably with TLS. Example:
`DATABASE_URL=postgresql+psycopg://user:password@host:5432/dailywork`.
Do not put a live database URL in git. Schema changes are versioned with Alembic. Review migration files and test them against a backup before upgrading production. For databases created by an earlier Dailywork release before Alembic was introduced, back up first and verify the existing schema, then run `docker compose run --rm dailywork alembic stamp 0001_initial` to mark the baseline without recreating tables; do not run `upgrade` on an unstamped existing database, as it will attempt to create the baseline tables.

## Hosting platforms
On a Docker-compatible host, use the Dockerfile and set the environment variables. If the platform manages HTTPS and routes to the container, set `SESSION_COOKIE_SECURE=true` and configure `TRUSTED_ORIGINS` with your exact HTTPS domain. Use a persistent disk for uploads/data or managed PostgreSQL. The app needs an outbound connection only for configured AI provider integrations.

## Render Blueprint (Docker + PostgreSQL)

The repository includes `render.yaml` as a starter Blueprint. It creates a Docker web service in Singapore, managed PostgreSQL, and a persistent disk for uploads/data. It is intentionally configured with `autoDeploy: false` so production releases are approved manually. The Blueprint uses paid plans; review the Render plan/pricing shown before approving resource creation. Do not create it without confirming costs.

1. Ensure your GitHub repository is connected to Render. In Render Dashboard, choose **New > Blueprint**, select this repository and branch `main`, and review the proposed services/plans.
2. When prompted, enter the real administrator email address for `ADMIN_EMAIL`. Never use a placeholder or commit passwords. Render generates `SECRET_KEY`.
3. Approve the Blueprint to provision the web service, database, and persistent disk. This creates resources but does not deploy automatically on every commit.
4. Open the web service, verify its environment values, then trigger the first manual deploy. Wait for `/ready` health check to pass and copy the assigned HTTPS URL.
5. Set `PUBLIC_APP_URL` to the assigned URL if the self-reference did not resolve. `TRUSTED_ORIGINS` may remain empty for same-origin use; if set, use the exact HTTPS origin only (no path/trailing slash).
6. Bootstrap the administrator securely. Render's Docker service shell can be used to run `python scripts/bootstrap_admin.py` after the first deploy; it prompts for a password without echo. If shell access is unavailable, use the existing registration flow for the configured admin email then run the bootstrap script.
7. Test account registration/login, create and update a task, reload and confirm persistence, test uploads, logout, and confirm `/ready`. Configure SMTP and verify password-reset email separately before enabling it.
8. Before launch, check the database backup strategy, download/restore a test backup, and add a custom domain only after DNS/HTTPS is verified.

**Important:** Render managed Postgres and persistent disk have separate billing and backup policies. This starter Blueprint is not a completed production deployment; resource creation, secrets, email, domain, backup verification, and smoke tests remain operator tasks. Render's free database is not used here because free database instances expire.

## PWA verification

The service worker is exposed at `/sw.js` with root scope and caches only the application shell (HTML entry point and static assets). API responses are excluded from cache. Verify after deployment:
1. Open the app over HTTPS and confirm the browser installs/updates the service worker.
2. Reload once while online, then test offline navigation to the app shell.
3. Confirm authenticated API data is not available offline and is never served from the service-worker cache.
4. After a release, verify the new shell cache version is activated and the old cache is removed.

## Checks / health
- `/health`: process liveness.
- `/ready`: database readiness (returns 503 if DB cannot be reached).
- Container health check uses `/ready`.

## Automated SQLite backups

The repository includes a verified online SQLite backup utility. For Docker Compose, keep backups in the persistent data volume:

```bash
docker compose exec -T dailywork python scripts/backup_sqlite.py --destination /app/data/backups --retention-days 30
```

It uses SQLite's online backup API, checks the copy with `PRAGMA integrity_check`, writes a SHA-256 sidecar, and keeps backup files private (mode 0600). It does **not** support PostgreSQL; use `pg_dump` and a managed backup/snapshot policy for PostgreSQL.

To verify a selected backup before restoring it, run:

```bash
docker compose exec -T dailywork python scripts/backup_sqlite.py --verify-backup /app/data/backups/DAILYWORK-BACKUP.sqlite3
```

The verifier checks that the sidecar belongs to the selected filename, recomputes SHA-256, and runs SQLite's integrity check. Replace the example filename with the exact backup filename printed by the backup command.

Schedule the command daily using the host's scheduler (cron/systemd timer or the hosting platform's scheduled job). Example cron (runs at 02:15 daily; adapt the path to your deployment):

```cron
15 2 * * * cd /path/to/Dailywork && docker compose exec -T dailywork python scripts/backup_sqlite.py --destination /app/data/backups --retention-days 30 >> /var/log/dailywork-backup.log 2>&1
```

### SQLite restore drill

**Stop the application first. Never restore while the app is running or holding the SQLite database open.** The restore script verifies the backup checksum and database integrity, copies the restore into a temporary file, verifies it again, then atomically replaces the destination. If a destination database exists, it creates a verified safety backup before replacement.

1. Stop: `docker compose stop dailywork`.
2. Choose the exact backup file and verify it (replace the placeholder):
   `docker compose run --rm dailywork python scripts/backup_sqlite.py --verify-backup /app/data/backups/DAILYWORK-BACKUP.sqlite3`.
3. Restore interactively (it requires typing `RESTORE`):
   `docker compose run --rm dailywork python scripts/restore_sqlite.py --backup /app/data/backups/DAILYWORK-BACKUP.sqlite3 --safety-backup-dir /app/data/pre-restore-backups`.
   The default target is the configured SQLite database URL (`sqlite:///./data/dailywork.db` in Compose).
4. Start: `docker compose up -d dailywork`; verify `/ready` and sign in. Keep the original and pre-restore safety backups until the restored app is confirmed.

Backups contain personal student data. Store them on encrypted storage, restrict access, and preferably copy them to a separate provider/location. A backup on the same disk does not protect against disk failure.

## Release checklist
- [ ] Real domain and HTTPS configured.
- [ ] Production secret generated and not committed.
- [ ] Secure cookies enabled.
- [ ] Admin email and trusted origins set.
- [ ] SMTP configured and password reset flow verified, if account recovery is enabled.
- [ ] Database is persistent and backups/restores tested.
- [ ] Health/readiness checked (`/health`, `/ready`).
- [ ] Admin System Monitoring panel checked (database status, active/suspended user counts).
- [ ] Admin audit log verified for role/status changes; confirm admin-only access.
- [ ] CI green on supported Python versions and JS syntax.
- [ ] Provider credentials and billing/rate limits checked if AI enabled.
- [ ] `/privacy` page updated with operator identity, contact, actual AI/email providers, data retention, and legal review.
- [ ] Account deletion tested; backup-retention behavior documented.
- [ ] Upload policies and privacy notice reviewed.
- [ ] Security review completed.

**Deployment is not complete until a hosting account, domain, production secrets, and a persistent database are configured.**
