from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import Schedule, User
from app.schemas import ScheduleIn
from app.deps import current_user
import csv, io
from pydantic import ValidationError

router = APIRouter(prefix="/api/schedules", tags=["schedules"])
MAX_CSV_BYTES = 2 * 1024 * 1024
MAX_CSV_ROWS = 500

def ensure_no_overlap(user_id: int, payload: dict, db: Session, exclude_id: int | None = None):
    query = db.query(Schedule).filter(
        Schedule.user_id == user_id,
        Schedule.weekday == payload["weekday"],
        Schedule.start_time < payload["end_time"],
        Schedule.end_time > payload["start_time"],
    )
    if exclude_id is not None:
        query = query.filter(Schedule.id != exclude_id)
    if query.first():
        raise HTTPException(409, "Jadwal bertabrakan dengan jadwal kuliah lain.")

@router.get("")
def list_schedule(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(Schedule).filter_by(user_id=user.id).order_by(Schedule.weekday, Schedule.start_time).all()

@router.post("")
def create(payload: ScheduleIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    values = payload.model_dump()
    ensure_no_overlap(user.id, values, db)
    item = Schedule(user_id=user.id, **values)
    db.add(item); db.commit(); db.refresh(item); return item

@router.put("/{item_id}")
def update(item_id: int, payload: ScheduleIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = db.get(Schedule, item_id)
    if not item or item.user_id != user.id: raise HTTPException(404, "Schedule not found")
    values = payload.model_dump()
    ensure_no_overlap(user.id, values, db, exclude_id=item.id)
    for k, v in values.items(): setattr(item, k, v)
    db.commit(); db.refresh(item); return item

@router.delete("/{item_id}")
def delete(item_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    item = db.get(Schedule, item_id)
    if not item or item.user_id != user.id: raise HTTPException(404, "Schedule not found")
    db.delete(item); db.commit(); return {"ok": True}

@router.post("/import-csv")
async def import_csv(file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(400, "Upload CSV")
    raw = await file.read(MAX_CSV_BYTES + 1)
    if len(raw) > MAX_CSV_BYTES:
        raise HTTPException(413, "CSV too large (max 2 MB)")
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        required = {"course", "weekday", "start_time", "end_time"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise HTTPException(400, "CSV columns required: course, weekday, start_time, end_time")
        validated = []
        for index, row in enumerate(reader, start=2):
            if index > MAX_CSV_ROWS + 1:
                raise HTTPException(400, f"CSV row limit is {MAX_CSV_ROWS}")
            payload = ScheduleIn(
                course=row.get("course", ""), lecturer=row.get("lecturer", ""),
                weekday=int(row.get("weekday", "")), start_time=row.get("start_time", ""),
                end_time=row.get("end_time", ""), room=row.get("room", "")
            )
            validated.append(payload.model_dump())
    except HTTPException:
        raise
    except (UnicodeDecodeError, csv.Error, ValueError, TypeError, ValidationError):
        raise HTTPException(400, "Invalid CSV row data. Check weekday (0-6) and 24-hour start/end times.")
    existing = db.query(Schedule).filter_by(user_id=user.id).all()
    occupied = [(item.weekday, item.start_time, item.end_time) for item in existing]
    for payload in validated:
        for weekday, start, end in occupied:
            if weekday == payload["weekday"] and start < payload["end_time"] and end > payload["start_time"]:
                raise HTTPException(409, "CSV berisi jadwal yang bertabrakan dengan jadwal tersimpan atau baris lain.")
        occupied.append((payload["weekday"], payload["start_time"], payload["end_time"]))
    for payload in validated:
        db.add(Schedule(user_id=user.id, **payload))
    db.commit()
    return {"imported": len(validated)}
