from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db import get_db
from app.models import Task, User
from app.schemas import TaskIn
from app.deps import current_user
router=APIRouter(prefix="/api/tasks",tags=["tasks"])
def owned(task_id, user, db):
    task=db.get(Task,task_id)
    if not task or task.user_id != user.id: raise HTTPException(404,"Task not found")
    return task
@router.get("")
def list_tasks(user:User=Depends(current_user),db:Session=Depends(get_db)):
    return db.query(Task).filter_by(user_id=user.id).order_by(Task.due_date).all()
@router.post("")
def create_task(payload:TaskIn,user:User=Depends(current_user),db:Session=Depends(get_db)):
    task=Task(user_id=user.id,**payload.model_dump());db.add(task);db.commit();db.refresh(task);return task
@router.put("/{task_id}")
def update_task(task_id:int,payload:TaskIn,user:User=Depends(current_user),db:Session=Depends(get_db)):
    task=owned(task_id,user,db)
    for k,v in payload.model_dump().items(): setattr(task,k,v)
    if task.status=="done": task.reminder_sent=True
    db.commit();db.refresh(task);return task
@router.delete("/{task_id}")
def delete_task(task_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    task=owned(task_id,user,db);db.delete(task);db.commit();return {"ok":True}
