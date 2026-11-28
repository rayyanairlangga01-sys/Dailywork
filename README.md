# Dailywork

**Dailywork** is a student-focused productivity web app for tasks, schedules, study planning, notes, focus sessions, and AI-powered study support.

## Features
- Dashboard with progress, deadlines, and class schedule.
- Task CRUD, status and priority, search/filter.
- Smart Priorities: explainable task ranking based on deadline, priority and status (heuristic, not ML).
- Monthly calendar combining due dates and classes.
- Browser deadline reminders (notifications work only while browser/app can run; not server push).
- Weekly analytics and completed-task trend.
- Focus timer / Pomodoro.
- Study planner with deterministic study sessions and review cadence.
- Course notes CRUD.
- AI Tutor and Assistant adapter (needs a compatible provider configured).
- Profile, admin and owner-only developer endpoints; admin user search, role/status controls, audit trail and system monitoring. Secure admin bootstrap script (`scripts/bootstrap_admin.py`) prompts for credentials and never writes passwords into the repository.
- Password change, email-based recovery (SMTP must be configured; single-use 30-minute reset tokens), and verified self-service account deletion.
- Public privacy policy template at `/privacy` (replace operator/contact placeholders before launch).
- Document text extraction for PDF, DOCX, TXT and Markdown (8 MB limit).
- Responsive frontend, theme switch, PWA shell cache, optional Kivy companion.
- FastAPI backend with per-user ownership checks and cookie auth.

## Tech
Python 3.11+, FastAPI, SQLAlchemy, SQLite for local development, PostgreSQL supported, HTML/CSS/JavaScript, Docker.

## Quick start (local)
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Set a unique SECRET_KEY (see below)
alembic upgrade head
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000. API docs are available at /docs in development only.

Generate a secret:
```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

## Docker
```bash
cp .env.example .env
# Configure the environment file; for production set ENVIRONMENT=production,
# SESSION_COOKIE_SECURE=true and a long random SECRET_KEY.
docker compose up --build -d
docker compose logs -f dailywork
```
The compose file binds to localhost by default and stores persistent app data in a named volume. Put a TLS reverse proxy in front before exposing it publicly. Read [deployment](docs/DEPLOYMENT.md), including the verified SQLite backup utility and restore drill.

## Optional Kivy companion (read-only tasks)
Install its dependencies and launch from the repository root:

```bash
pip install -r kivy_companion/requirements.txt
python -m kivy_companion.main
```

Enter the server origin in the companion's login screen. On the same computer use `http://127.0.0.1:8000`; on a phone or another computer, use the host's reachable LAN address or HTTPS domain. Use HTTPS for real accounts; plain HTTP exposes credentials and session traffic to the network. It keeps the authenticated session in memory, shows the task list, supports refresh and logout, and does not edit task data. This is a desktop companion prototype; mobile packaging and device testing are not included in the web app's CI.

## Tests
```bash
pytest -q
node --check web/app.js
```
CI runs tests on Python 3.11 and 3.12 and checks JavaScript syntax.

## Configuration
See [.env.example](.env.example). For production, configure secure cookies, a secret, an admin email, and trusted origins when reverse-proxy URL differs. AI features require a compatible OpenAI-style endpoint, API key and model.

## Known limitations / before public launch
- No email verification. The privacy policy is a starter template and must be reviewed/filled by the deployment operator. Configure SMTP and the public HTTPS URL to enable account recovery.
- Initial Alembic migration is included; review and test every future migration before deployment. Existing pre-Alembic databases need a one-time baseline stamp after backup and schema verification.
- Rate limiting is in-process (not shared between workers); use Redis-backed limits for multi-worker deployments.
- No full CSRF token system; API origin validation and SameSite cookie are defense-in-depth, not a substitute for a security review.
- Browser reminders are not push notifications and may not fire if browser is closed/suspended.
- Study planning is rule-based; priority ranking is a heuristic; AI requires external credentials.
- Google Drive, email/push reminders, LMS integrations and isolated code execution are not implemented.
- Document uploads are limited, temporary, and text extraction only; do not upload sensitive/private documents to an untrusted deployment.
- Back up the persistent data volume and database regularly.

## Repository
`app/` backend · `web/` frontend · `tests/` tests · `docs/` guides · `kivy_companion/` companion client.
