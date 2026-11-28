# Deployment guide
## Local
1. Install Python 3.11+.
2. `python -m venv .venv` and activate.
3. `pip install -r requirements.txt`.
4. Copy `.env.example` to `.env`; generate `SECRET_KEY`.
5. Run `uvicorn app.main:app --reload`.
6. Visit `http://localhost:8000`.

## Docker
Install Docker; copy `.env.example` to `.env`, customize secrets, then:
`docker compose up --build -d`
Logs: `docker compose logs -f`.

## Render / Railway / Fly.io
- Build: `pip install -r requirements.txt`
- Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Set environment variables from `.env.example`.
- Mount persistent volume for SQLite/uploads or use managed PostgreSQL.
- Configure health check `/health`.

## Production checklist
- PostgreSQL DATABASE_URL
- HTTPS and SESSION_COOKIE_SECURE=true
- Strong random SECRET_KEY
- Restrict upload size and scan files
- Email verification, CSRF protection, rate limiting
- Backups, logging/monitoring, secrets management
- Do not enable code execution on public hosts
- Reminder scheduler + email/push provider still needs deployment configuration
