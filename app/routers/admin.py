from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import User, Task, Schedule, Note, StudyPlan
from app.deps import admin_user, developer_user

router = APIRouter(prefix="/api/admin", tags=["admin"])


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
        {"id": u.id, "name": u.name, "email": u.email, "admin": u.is_admin, "created_at": u.created_at.isoformat()}
        for u in db.query(User).order_by(User.created_at.desc()).limit(200)
    ]


@router.get("/developer/diagnostics")
def diagnostics(_: User = Depends(developer_user)):
    return {"service": "Daily work", "status": "ok", "developer_mode": True, "environment": "protected"}
