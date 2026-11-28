from fastapi import APIRouter, Depends, HTTPException, Response, Request
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import User
from app.schemas import RegisterIn, LoginIn, ProfileIn, PasswordChangeIn
from app.security import hash_password, verify_password, create_token, decode_session
from app.deps import current_user
from app.config import settings

router = APIRouter(prefix="/api/auth", tags=["auth"])

@router.post("/register")
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    email = payload.email
    if db.query(User).filter_by(email=email).first():
        raise HTTPException(409, "Email already registered")
    user = User(
        name=payload.name,
        email=email,
        password_hash=hash_password(payload.password),
        is_admin=bool(settings.admin_email and email == settings.admin_email.strip().lower()),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"id": user.id, "name": user.name, "email": user.email}

@router.post("/login")
def login(payload: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter_by(email=payload.email.strip().lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Email or password incorrect")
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
    db.commit()
    response.delete_cookie("dw_session", path="/", secure=settings.session_cookie_secure, httponly=True, samesite="lax")
    return {"ok": True, "message": "Password changed. Please sign in again."}
