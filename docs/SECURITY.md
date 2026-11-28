# Security notes

## Controls implemented
- Password hashing uses PBKDF2-SHA256 with a unique random salt.
- Session JWT is stored in an HttpOnly cookie with SameSite=Lax; secure-cookie flag is configurable and required by production startup.
- Session tokens carry a per-user token version. Logout increments this version and invalidates the current token server-side.
- User-owned task, schedule, note and plan resources are checked by user ID.
- Admin and owner diagnostics require server-side authorization.
- Pydantic input validation for task, schedule, note, profile and study-plan fields.
- File extensions allowlisted, document upload limited to 8 MB and extraction temporary files removed; CSV import limited to 2 MB / 500 rows and schema validated.
- Login/register/password-reset/AI rate limits (per process) with periodic cleanup of expired client buckets, same-origin/trusted-origin checks for unsafe API requests (production rejects missing Origin), and security response headers.
- Production startup rejects the placeholder/short secret, insecure cookie configuration and missing admin email.
- API docs disabled in production; health and DB readiness routes are separate.
- Docker runs as a non-root user, excludes secrets and local data from build context, and uses a persistent data volume.
- Alembic migration system and SQLite backup/restore helper.

## Remaining risks / recommended before public launch
- Rate limiting is process-local; configure a shared Redis limiter if multi-worker or multi-instance.
- CSRF protection is origin validation plus SameSite cookie, not a synchronizer-token design; perform a security review.
- Email verification is not implemented. Account deletion is available and removes the user's tasks, schedules, notes, study plans, and reset tokens; retained backups may still contain historical data until retention expires. Password reset email delivery is disabled until SMTP is configured.
- Logout and password changes increment the per-user token version, revoking previously issued sessions.
- Password recovery uses random single-use tokens stored as SHA-256 hashes, expires after 30 minutes, and returns a non-enumerating request response.
- Uploaded document extraction is not malware scanning and should not be used for sensitive documents in an untrusted environment.
- Add privacy policy, retention policy, logging/monitoring, backup encryption, and restore testing.
- Never expose a code runner; user-supplied code must be sandboxed with strict resource/network isolation if implemented.
- Protect secrets and user data; never commit .env, tokens, backups, or databases.

This document is not a security certification.
