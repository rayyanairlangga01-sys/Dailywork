from app.config import settings
from pathlib import Path
import httpx

async def upload_to_drive(access_token: str, file_path: str, filename: str | None = None):
    # Minimal OAuth Drive upload endpoint; caller must supply user-authorized token.
    name = filename or Path(file_path).name
    async with httpx.AsyncClient(timeout=60) as client:
        with open(file_path, "rb") as fp:
            resp = await client.post(
                "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id,name,webViewLink",
                headers={"Authorization": f"Bearer {access_token}"},
                files={"file": (name, fp, "application/octet-stream")},
                data={"metadata": '{"name": "' + name.replace('"','') + '"}'}
            )
    resp.raise_for_status()
    return resp.json()
