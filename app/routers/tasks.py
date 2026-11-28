from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import Task, User
from app.schemas import TaskIn
from app.deps import current_user

router = APIRouter(prefix="/api/tasks", tags=["tasks"])

def owned(task_id: int, user: User, db: Session) -> Task:
    task = db.get(Task, task_id)
    if not task or task.user_id != user.id:
        raise HTTPException(404, "Task not found")
    return task

@router.get("")
def list_tasks(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return (
        db.query(Task)
        .filter(Task.user_id == user.id)
        .order_by(Task.due_date.is_(None), Task.due_date, Task.id)
        .all()
    )

@router.post("")
def create_task(payload: TaskIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    task = Task(user_id=user.id, **payload.model_dump())
    db.add(task)
    db.commit()
    db.refresh(task)
    return task

@router.put("/{task_id}")
def update_task(task_id: int, payload: TaskIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    task = owned(task_id, user, db)
    for key, value in payload.model_dump().items():
        setattr(task, key, value)
    task.reminder_sent = task.status == "done"
    db.commit()
    db.refresh(task)
    return task

@router.delete("/{task_id}")
def delete_task(task_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    task = owned(task_id, user, db)
    db.delete(task)
    db.commit()
    return {"ok": True}
