from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import Schedule, User
from app.schemas import ScheduleIn
from app.deps import current_user
import csv, io
router=APIRouter(prefix="/api/schedules",tags=["schedules"])
@router.get("")
def list_schedule(user:User=Depends(current_user),db:Session=Depends(get_db)):
    return db.query(Schedule).filter_by(user_id=user.id).order_by(Schedule.weekday,Schedule.start_time).all()
@router.post("")
def create(payload:ScheduleIn,user:User=Depends(current_user),db:Session=Depends(get_db)):
    item=Schedule(user_id=user.id,**payload.model_dump());db.add(item);db.commit();db.refresh(item);return item
@router.put("/{item_id}")
def update(item_id:int,payload:ScheduleIn,user:User=Depends(current_user),db:Session=Depends(get_db)):
    item=db.get(Schedule,item_id)
    if not item or item.user_id!=user.id: raise HTTPException(404)
    for k,v in payload.model_dump().items():setattr(item,k,v)
    db.commit();db.refresh(item);return item
@router.delete("/{item_id}")
def delete(item_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    item=db.get(Schedule,item_id)
    if not item or item.user_id!=user.id:raise HTTPException(404)
    db.delete(item);db.commit();return {"ok":True}
@router.post("/import-csv")
async def import_csv(file:UploadFile=File(...),user:User=Depends(current_user),db:Session=Depends(get_db)):
    if not file.filename.lower().endswith(".csv"): raise HTTPException(400,"Upload CSV")
    content=(await file.read()).decode("utf-8-sig")
    reader=csv.DictReader(io.StringIO(content))
    count=0
    for row in reader:
        item=Schedule(user_id=user.id,course=row["course"],lecturer=row.get("lecturer",""),weekday=int(row["weekday"]),start_time=row["start_time"],end_time=row["end_time"],room=row.get("room",""))
        db.add(item);count+=1
    db.commit();return {"imported":count}
