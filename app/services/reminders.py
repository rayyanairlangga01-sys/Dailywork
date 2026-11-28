from datetime import date, timedelta
from sqlalchemy.orm import Session
from app.models import Task

def due_soon_tasks(db: Session, days=2):
    target = date.today() + timedelta(days=days)
    return db.query(Task).filter(Task.due_date == target, Task.status != "done", Task.reminder_sent == False).all()

def mark_reminded(task: Task, db: Session):
    task.reminder_sent = True
    db.commit()
# Production notification delivery requires email/push provider credentials.
