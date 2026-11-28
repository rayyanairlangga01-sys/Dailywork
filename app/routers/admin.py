from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import User,Task,Schedule
from app.deps import admin_user, developer_user
router=APIRouter(prefix="/api/admin",tags=["admin"])
@router.get("/stats")
def stats(_:User=Depends(admin_user),db:Session=Depends(get_db)):
    return {"users":db.query(User).count(),"tasks":db.query(Task).count(),"schedules":db.query(Schedule).count()}
@router.get("/users")
def users(_:User=Depends(admin_user),db:Session=Depends(get_db)):
    return [{"id":u.id,"name":u.name,"email":u.email,"admin":u.is_admin} for u in db.query(User).limit(200)]
@router.get("/developer/diagnostics")
def diagnostics(_:User=Depends(developer_user)):
    return {"service":"Daily work","status":"ok","developer_mode":True,"environment":"protected"}
