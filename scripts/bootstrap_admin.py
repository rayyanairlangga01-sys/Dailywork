#!/usr/bin/env python3
"""Securely create or restore the configured Dailywork administrator.

Run after database migrations: python scripts/bootstrap_admin.py
The password is prompted (not echoed) and is never stored in source or logs.
"""
from getpass import getpass
from pathlib import Path
import sys
from sqlalchemy.orm import Session

# Ensure direct execution from scripts/ resolves the project package.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import settings
from app.db import SessionLocal
from app.models import User
from app.security import hash_password


def bootstrap_admin(db: Session, email: str, name: str, password: str) -> User:
    configured_email = settings.admin_email.strip().lower()
    normalized_email = email.strip().lower()
    if not configured_email:
        raise ValueError("Set ADMIN_EMAIL in environment before bootstrapping.")
    if normalized_email != configured_email:
        raise ValueError("Email must match the configured ADMIN_EMAIL.")
    if len(password) < 12:
        raise ValueError("Admin password must be at least 12 characters.")
    user = db.query(User).filter_by(email=normalized_email).first()
    if user is None:
        user = User(email=normalized_email, name=name.strip() or "Cipungganteng",
                    password_hash=hash_password(password), is_admin=True)
        db.add(user)
    else:
        user.name = name.strip() or "Cipungganteng"
        user.password_hash = hash_password(password)
        user.is_admin = True
        user.is_active = True  # restore the configured admin if it was suspended
        user.token_version += 1  # revoke any existing sessions after credential reset
    db.commit()
    db.refresh(user)
    return user


def main() -> int:
    if not settings.admin_email.strip():
        print("ERROR: Set ADMIN_EMAIL in .env first.")
        return 2
    name = input(f"Admin display name [{settings.admin_name}]: ").strip() or settings.admin_name
    password = getpass("New admin password (12+ characters): ")
    confirmation = getpass("Confirm password: ")
    if password != confirmation:
        print("ERROR: Passwords do not match.")
        return 2
    db = SessionLocal()
    try:
        user = bootstrap_admin(db, settings.admin_email, name, password)
        print(f"Admin ready: {user.email} (display name: {user.name})")
        print("Password was not displayed or written to disk by this script.")
        return 0
    except ValueError as exc:
        print(f"ERROR: {exc}")
        return 2
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
