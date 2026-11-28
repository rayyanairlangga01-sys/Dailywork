from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from app.deps import current_user
from app.models import User
from app.config import settings
from app.services.documents import extract_text
from pathlib import Path
import uuid
router=APIRouter(prefix="/api/documents",tags=["documents"])
@router.post("/extract")
async def extract(file:UploadFile=File(...),user:User=Depends(current_user)):
    suffix=Path(file.filename or "").suffix.lower()
    if suffix not in {".pdf",".docx",".txt",".md"}:raise HTTPException(400,"Unsupported file type")
    path=Path(settings.upload_dir)/f"{uuid.uuid4().hex}{suffix}"
    path.write_bytes(await file.read())
    try:return {"filename":file.filename,"text":extract_text(str(path))}
    except Exception as e:raise HTTPException(400,str(e))
