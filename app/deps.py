from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import User
from app.security import decode_token
from app.config import settings

def current_user(request: Request, db: Session = Depends(get_db)):
    token = request.cookies.get("dw_session")
    uid = decode_token(token) if token else None
    user = db.get(User, uid) if uid else None
    if not user: raise HTTPException(401, "Please sign in")
    return user
def admin_user(user: User = Depends(current_user)):
    if not user.is_admin: raise HTTPException(403, "Admin only")
    return user
def developer_user(user: User = Depends(current_user)):
    if not settings.owner_email or user.email.lower() != settings.owner_email.lower():
        raise HTTPException(403, "Developer mode is restricted to configured owner")
    return user
