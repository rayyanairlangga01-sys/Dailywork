from fastapi import APIRouter, Depends, HTTPException, Response, Request
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.db import get_db
from app.models import User, PasswordResetToken, Task, Schedule, Note, StudyPlan
from app.schemas import RegisterIn, LoginIn, ProfileIn, PasswordChangeIn, PasswordResetRequestIn, PasswordResetIn, AccountDeleteIn
from app.security import hash_password, verify_password, create_token, decode_session, hash_reset_token
from app.deps import current_user
from app.config import settings
from app.services.email import send_password_reset_email
from datetime import datetime, timedelta
import secrets
import logging

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["auth"])

# Perform the same password-hash work for unknown emails to reduce login timing leaks.
_DUMMY_PASSWORD_HASH = hash_password("dailywork-invalid-login-placeholder")

@router.post("/register")
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.query(User).filter_by(email=email).first():
        raise HTTPException(409, "Email already registered")
    user = User(
        name=payload.name,
        email=email,
        password_hash=hash_password(payload.password),
        is_admin=False,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # The unique email constraint is the final guard when two registrations
        # for the same normalized address race past the initial lookup.
        db.rollback()
        if db.query(User).filter_by(email=email).first():
            raise HTTPException(409, "Email already registered")
        raise
    db.refresh(user)
    return {"id": user.id, "name": user.name, "email": user.email}

@router.post("/login")
def login(payload: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter_by(email=payload.email.strip().lower()).first()
    password_hash = user.password_hash if user else _DUMMY_PASSWORD_HASH
    password_valid = verify_password(payload.password, password_hash)
    if not user or not password_valid:
        raise HTTPException(401, "Email or password incorrect")
    if not user.is_active:
        raise HTTPException(403, "Account suspended. Contact an administrator.")
    response.set_cookie(
        "dw_session",
        create_token(user.id, user.token_version),
        httponly=True,
        samesite="lax",
        secure=settings.session_cookie_secure,
        max_age=43200,
        path="/",
    )
    return {"user": {"id": user.id, "name": user.name, "email": user.email, "is_admin": user.is_admin}}

@router.post("/logout")
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get("dw_session")
    session = decode_session(token) if token else None
    if session:
        user = db.get(User, session[0])
        if user and user.token_version == session[1]:
            user.token_version += 1
            db.commit()
    response.delete_cookie("dw_session", path="/", secure=settings.session_cookie_secure, httponly=True, samesite="lax")
    return {"ok": True}

@router.get("/me")
def me(user: User = Depends(current_user)):
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "student_id": user.student_id,
        "program": user.program,
        "is_admin": user.is_admin,
    }

@router.put("/profile")
def profile(payload: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    user.name = payload.name
    user.student_id = payload.student_id.strip() if payload.student_id else None
    user.program = payload.program.strip() if payload.program else None
    db.commit()
    db.refresh(user)
    return {"ok": True, "name": user.name}

@router.post("/password/change")
def change_password(payload: PasswordChangeIn, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1
    # A password change must invalidate any outstanding reset links.
    db.query(PasswordResetToken).filter_by(user_id=user.id, used_at=None).delete(synchronize_session=False)
    db.commit()
    response.delete_cookie("dw_session", path="/", secure=settings.session_cookie_secure, httponly=True, samesite="lax")
    return {"ok": True, "message": "Password changed. Please sign in again."}

@router.post("/password/reset-request")
def request_password_reset(payload: PasswordResetRequestIn, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter_by(email=email).first()
    if user and settings.smtp_host and settings.smtp_from:
        now = datetime.utcnow()
        cooldown = db.query(PasswordResetToken).filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.created_at >= now - timedelta(minutes=5),
        ).first()
        if cooldown:
            return {"ok": True, "message": "If the account exists, a reset link will be sent."}
        raw_token = secrets.token_urlsafe(32)
        db.query(PasswordResetToken).filter_by(user_id=user.id, used_at=None).delete()
        reset_record = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_reset_token(raw_token),
            expires_at=now + timedelta(minutes=30),
        )
        db.add(reset_record)
        db.commit()
        try:
            delivered = send_password_reset_email(user.email, raw_token)
            if not delivered:
                db.delete(reset_record)
                db.commit()
        except Exception:
            logger.exception("Password reset email delivery failed")
            db.delete(reset_record)
            db.commit()
    return {"ok": True, "message": "If the account exists, a reset link will be sent."}

@router.post("/password/reset")
def reset_password(payload: PasswordResetIn, db: Session = Depends(get_db)):
    now = datetime.utcnow()
    record = db.query(PasswordResetToken).filter_by(token_hash=hash_reset_token(payload.token)).first()
    if not record or record.used_at or record.expires_at <= now:
        raise HTTPException(400, "Reset link is invalid or expired")
    user = db.get(User, record.user_id)
    if not user:
        raise HTTPException(400, "Reset link is invalid or expired")
    # Consume this exact token atomically. A second request racing with this
    # one must observe zero updated rows and cannot overwrite the new password.
    claimed = db.query(PasswordResetToken).filter(
        PasswordResetToken.id == record.id,
        PasswordResetToken.used_at.is_(None),
        PasswordResetToken.expires_at > now,
    ).update({"used_at": now}, synchronize_session=False)
    if claimed != 1:
        db.rollback()
        raise HTTPException(400, "Reset link is invalid or expired")
    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1
    db.query(PasswordResetToken).filter(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.used_at.is_(None),
    ).update({"used_at": now}, synchronize_session=False)
    db.commit()
    return {"ok": True, "message": "Password reset. Please sign in."}


@router.delete("/account")
def delete_account(payload: AccountDeleteIn, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(400, "Current password is incorrect")
    db.query(PasswordResetToken).filter_by(user_id=user.id).delete(synchronize_session=False)
    db.query(Task).filter_by(user_id=user.id).delete(synchronize_session=False)
    db.query(Schedule).filter_by(user_id=user.id).delete(synchronize_session=False)
    db.query(Note).filter_by(user_id=user.id).delete(synchronize_session=False)
    db.query(StudyPlan).filter_by(user_id=user.id).delete(synchronize_session=False)
    db.delete(user)
    db.commit()
    response.delete_cookie("dw_session", path="/", secure=settings.session_cookie_secure, httponly=True, samesite="lax")
    return {"ok": True, "message": "Account and associated data deleted."}
