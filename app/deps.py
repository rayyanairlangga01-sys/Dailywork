from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import User
from app.security import decode_session
from app.config import settings

def current_user(request: Request, db: Session = Depends(get_db)):
    token = request.cookies.get("dw_session")
    session = decode_session(token) if token else None
    user = db.get(User, session[0]) if session else None
    if not user or session[1] != user.token_version or not user.is_active: raise HTTPException(401, "Please sign in")
    return user
def admin_user(user: User = Depends(current_user)):
    if not user.is_admin: raise HTTPException(403, "Admin only")
    return user
def developer_user(user: User = Depends(current_user)):
    if not settings.owner_email.strip() or user.email.strip().lower() != settings.owner_email.strip().lower():
        raise HTTPException(403, "Developer mode is restricted to configured owner")
    return user
