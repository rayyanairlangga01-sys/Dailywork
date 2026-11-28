from fastapi import APIRouter, Depends
from pydantic import BaseModel
from app.deps import current_user
from app.models import User
from app.services.assistant import ask_ai
router=APIRouter(prefix="/api/assistant",tags=["assistant"])
class Ask(BaseModel): prompt:str
@router.post("/ask")
async def ask(payload:Ask,user:User=Depends(current_user)):
    return {"answer":await ask_ai(payload.prompt)}
