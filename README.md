# Dailywork

A student-focused productivity platform for organizing tasks, class schedules, documents, and daily workflows.

## Tech stack
- Python 3.11+
- FastAPI REST backend
- SQLAlchemy + SQLite (database URL configurable)
- Vanilla HTML/CSS/JavaScript frontend
- Optional Kivy mobile companion

## Features currently in the MVP
- User registration, authentication, profile and logout
- Task management with priority/status
- Schedule management and CSV import
- Dashboard
- Assistant API adapter (requires configured provider credentials)
- Admin dashboard and owner-restricted diagnostics
- PDF/DOCX/TXT document extraction utilities
- Google Drive upload service scaffold
- H-2 reminder service scaffold

## Quick start
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Visit http://127.0.0.1:8000. Interactive API docs are at /docs.

## Run tests
```bash
pytest -q
```

GitHub Actions CI runs the tests on Python 3.11 and 3.12 for pushes and pull requests.

## Docker
```bash
docker compose up --build
```

## Repository layout
- `app/`: API, models, auth, routers, and services
- `web/`: frontend
- `kivy_companion/`: optional mobile client
- `tests/`: automated tests
- `docs/`: deployment and security guidance

## Roadmap / not yet complete
Google Drive OAuth integration, scheduled reminder delivery, LMS auto-submit integrations, coding-center UI, and isolated code execution are not complete. Auto-submission and integrations must use official APIs and explicit user consent. This repo is an MVP foundation, not a production-ready service.

## Security notes
- Keep `.env`, credentials, tokens, local databases, and private user data out of git.
- Set a strong `SECRET_KEY` and configure `ADMIN_EMAIL` and `OWNER_EMAIL` before deployment.
- Read [Security](docs/SECURITY.md) and [Deployment](docs/DEPLOYMENT.md).
