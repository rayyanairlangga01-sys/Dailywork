# Security notes
- Passwords stored with PBKDF2-SHA256 salts.
- Session token stored HttpOnly cookie.
- Owner-only developer diagnostics checked server-side against OWNER_EMAIL.
- Admin authorization checked server-side.
- Uploaded files are stored with generated names and accepted extension allowlist.
- Code runner intentionally omitted. Do not execute user-supplied code on server without container sandbox, resource limits, network isolation, and authorization.
- Before public deployment add CSRF protections, email verification, rate limiting, secure headers, and upload malware scanning.
