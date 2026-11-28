# Dailywork

Student productivity and daily assistant web application.

## Stack
- Python / FastAPI backend
- HTML, CSS, JavaScript web client
- SQLite (configurable database)
- Optional Kivy companion

## Features
- Authentication, profile and logout
- Tasks and priorities
- Schedule management and CSV import
- Dashboard
- Assistant adapter (requires API configuration)
- Admin and owner-protected diagnostics
- PDF/DOCX/TXT extraction utilities
- Drive upload service scaffolding
- H-2 reminder service scaffolding

## Quick start
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 and API docs at /docs.

## Status
This is an MVP foundation. Google Drive OAuth, reminder delivery scheduler, LMS auto-submit, coding-center UI and sandboxed code execution are not yet implemented. See README in the project archive and docs for details.

## Security
Do not commit .env, credentials, access tokens or real user data. Configure SECRET_KEY, ADMIN_EMAIL and OWNER_EMAIL before deployment.
