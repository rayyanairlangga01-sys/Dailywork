from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from app.deps import current_user
from app.models import User
from app.config import settings
from app.services.documents import extract_text
from pathlib import Path
import uuid

router = APIRouter(prefix="/api/documents", tags=["documents"])
MAX_DOCUMENT_BYTES = 8 * 1024 * 1024

@router.post("/extract")
async def extract(file: UploadFile = File(...), user: User = Depends(current_user)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".pdf", ".docx", ".txt", ".md"}:
        raise HTTPException(400, "Unsupported file type")
    raw = await file.read(MAX_DOCUMENT_BYTES + 1)
    if len(raw) > MAX_DOCUMENT_BYTES:
        raise HTTPException(413, "File too large (max 8 MB)")
    path = Path(settings.upload_dir) / f"{uuid.uuid4().hex}{suffix}"
    try:
        path.write_bytes(raw)
        return {"filename": Path(file.filename or "document").name, "text": extract_text(str(path))}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "Unable to read this document. Check that it is valid and not corrupted.")
    finally:
        path.unlink(missing_ok=True)
