from datetime import date, timedelta
from app.timeutils import local_today
import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import Note, StudyPlan, Task, User
from app.schemas import NoteIn, StudyPlanIn
from app.deps import current_user

router = APIRouter(prefix="/api/study", tags=["study"])

@router.get("/notes")
def list_notes(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(Note).filter_by(user_id=user.id).order_by(Note.updated_at.desc(), Note.id.desc()).all()

@router.post("/notes")
def create_note(payload: NoteIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    note = Note(user_id=user.id, **payload.model_dump())
    db.add(note); db.commit(); db.refresh(note)
    return note

@router.put("/notes/{note_id}")
def update_note(note_id: int, payload: NoteIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    note = db.get(Note, note_id)
    if not note or note.user_id != user.id:
        raise HTTPException(404, "Note not found")
    for key, value in payload.model_dump().items():
        setattr(note, key, value)
    db.commit(); db.refresh(note)
    return note

@router.delete("/notes/{note_id}")
def delete_note(note_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    note = db.get(Note, note_id)
    if not note or note.user_id != user.id:
        raise HTTPException(404, "Note not found")
    db.delete(note); db.commit()
    return {"ok": True}

def build_plan(name, target_date, subjects, daily_minutes, tasks):
    today = local_today()
    end = target_date or today + timedelta(days=13)
    days = max(1, (end - today).days + 1)
    plan = []
    tasks = sorted([t for t in tasks if t.status != "done"], key=lambda t: (t.due_date or date.max, {"high":0,"medium":1,"low":2}.get(t.priority,1)))
    for i in range(days):
        day = today + timedelta(days=i)
        # Alternating subjects and spaced review; create one compact session per day.
        subject = subjects[i % len(subjects)]
        focus_task = tasks[i % len(tasks)] if tasks else None
        if i and i % 4 == 3:
            action = f"Review ringkas dan latihan soal: {subject}"
        elif focus_task:
            action = f"Belajar {subject}; kerjakan/pecah tugas: {focus_task.title}"
        else:
            action = f"Belajar {subject}: baca materi dan buat catatan"
        plan.append({"date": day.isoformat(), "subject": subject, "minutes": daily_minutes, "activity": action, "type": "review" if i % 4 == 3 else "study"})
    return plan

@router.get("/plans")
def list_plans(user: User = Depends(current_user), db: Session = Depends(get_db)):
    plans = db.query(StudyPlan).filter_by(user_id=user.id).order_by(StudyPlan.created_at.desc()).all()
    return [{**{k:getattr(p,k) for k in ("id","name","target_date","daily_minutes","created_at")}, "subjects":json.loads(p.subjects_json), "sessions":json.loads(p.plan_json)} for p in plans]

@router.post("/plans")
def create_plan(payload: StudyPlanIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    tasks = db.query(Task).filter_by(user_id=user.id).all()
    sessions = build_plan(payload.name, payload.target_date, payload.subjects, payload.daily_minutes, tasks)
    item = StudyPlan(user_id=user.id, name=payload.name, target_date=payload.target_date, subjects_json=json.dumps(payload.subjects), daily_minutes=payload.daily_minutes, plan_json=json.dumps(sessions))
    db.add(item); db.commit(); db.refresh(item)
    return {"id":item.id,"name":item.name,"target_date":item.target_date,"daily_minutes":item.daily_minutes,"subjects":payload.subjects,"sessions":sessions}

@router.delete("/plans/{plan_id}")
def delete_plan(plan_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = db.get(StudyPlan, plan_id)
    if not item or item.user_id != user.id:
        raise HTTPException(404, "Study plan not found")
    db.delete(item); db.commit()
    return {"ok": True}
