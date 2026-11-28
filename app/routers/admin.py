from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.db import get_db
from app.models import User, Task, Schedule, Note, StudyPlan, AdminAuditLog
from app.deps import admin_user, developer_user
from app.config import settings

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _protected_admin_emails() -> set[str]:
    return {email.strip().lower() for email in (settings.admin_email, settings.owner_email) if email and email.strip()}

class RoleUpdate(BaseModel):
    is_admin: bool

class AccountStatusUpdate(BaseModel):
    is_active: bool


@router.get("/stats")
def stats(_: User = Depends(admin_user), db: Session = Depends(get_db)):
    tasks = db.query(Task)
    return {
        "users": db.query(User).count(),
        "admins": db.query(User).filter(User.is_admin.is_(True)).count(),
        "tasks": tasks.count(),
        "completed_tasks": tasks.filter(Task.status == "done").count(),
        "pending_tasks": tasks.filter(Task.status != "done").count(),
        "schedules": db.query(Schedule).count(),
        "notes": db.query(Note).count(),
        "study_plans": db.query(StudyPlan).count(),
    }


@router.get("/users")
def users(_: User = Depends(admin_user), db: Session = Depends(get_db)):
    return [
        {"id": u.id, "name": u.name, "email": u.email, "admin": u.is_admin, "active": u.is_active, "created_at": u.created_at.isoformat()}
        for u in db.query(User).order_by(User.created_at.desc()).limit(200)
    ]


@router.get("/users/search")
def search_users(
    _: User = Depends(admin_user),
    db: Session = Depends(get_db),
    q: str = Query(default="", max_length=255),
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    query = db.query(User)
    term = q.strip()
    if term:
        escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.filter(User.name.ilike(f"%{escaped}%", escape="\\") | User.email.ilike(f"%{escaped}%", escape="\\"))
    total = query.count()
    rows = query.order_by(User.created_at.desc(), User.id.desc()).offset(offset).limit(limit).all()
    return {
        "items": [
            {"id": u.id, "name": u.name, "email": u.email, "admin": u.is_admin, "active": u.is_active, "created_at": u.created_at.isoformat()}
            for u in rows
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/developer/diagnostics")
def diagnostics(_: User = Depends(developer_user)):
    return {"service": "Daily work", "status": "ok", "developer_mode": True, "environment": "protected"}



@router.patch("/users/{user_id}/role")
def update_user_role(
    user_id: int,
    payload: RoleUpdate,
    actor: User = Depends(admin_user),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    if target.id == actor.id:
        raise HTTPException(400, "You cannot change your own administrator role")
    protected_emails = _protected_admin_emails()
    if target.email.lower() in protected_emails and not payload.is_admin:
        raise HTTPException(403, "Configured administrator accounts cannot be demoted")
    if target.is_admin == payload.is_admin:
        return {"id": target.id, "is_admin": target.is_admin, "changed": False}
    target.is_admin = payload.is_admin
    target.token_version += 1
    db.add(AdminAuditLog(actor_user_id=actor.id, target_user_id=target.id, action="role_changed", detail="is_admin=" + str(payload.is_admin)))
    db.commit()
    db.refresh(target)
    return {"id": target.id, "is_admin": target.is_admin, "changed": True}


@router.patch("/users/{user_id}/status")
def update_user_status(
    user_id: int,
    payload: AccountStatusUpdate,
    actor: User = Depends(admin_user),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    if target.id == actor.id and not payload.is_active:
        raise HTTPException(400, "You cannot suspend your own account")
    protected_emails = {e.lower() for e in (settings.admin_email, settings.owner_email) if e}
    if target.email.lower() in protected_emails and not payload.is_active:
        raise HTTPException(403, "Configured administrator accounts cannot be suspended")
    if target.is_active == payload.is_active:
        return {"id": target.id, "is_active": target.is_active, "changed": False}
    target.is_active = payload.is_active
    target.token_version += 1
    db.add(AdminAuditLog(actor_user_id=actor.id, target_user_id=target.id, action="account_status", detail="is_active=" + str(payload.is_active)))
    db.commit()
    db.refresh(target)
    return {"id": target.id, "is_active": target.is_active, "changed": True}


@router.get("/audit-log")
def audit_log(
    _: User = Depends(admin_user),
    db: Session = Depends(get_db),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    query = db.query(AdminAuditLog)
    total = query.count()
    rows = query.order_by(AdminAuditLog.created_at.desc(), AdminAuditLog.id.desc()).offset(offset).limit(limit).all()
    return {"items": [{"id": row.id, "actor_id": row.actor_user_id, "target_id": row.target_user_id,
                      "action": row.action, "detail": row.detail, "created_at": row.created_at.isoformat()}
                     for row in rows], "total": total, "limit": limit, "offset": offset}


@router.get("/system")
def system_overview(_: User = Depends(admin_user), db: Session = Depends(get_db)):
    from datetime import datetime, timezone

    try:
        db.execute(text("SELECT 1"))
        database_status = "ok"
    except Exception:
        database_status = "unavailable"

    result = {
        "status": "operational" if database_status == "ok" else "degraded",
        "database": database_status,
        "database_engine": db.get_bind().dialect.name,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }
    if database_status != "ok":
        return result

    result.update({
        "users_total": db.query(User).count(),
        "users_active": db.query(User).filter(User.is_active.is_(True)).count(),
        "users_suspended": db.query(User).filter(User.is_active.is_(False)).count(),
        "audit_events": db.query(AdminAuditLog).count(),
    })
    return result
