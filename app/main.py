from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from app.db import Base,engine
from app.routers import auth,tasks,schedules,assistant,documents,admin,study

Base.metadata.create_all(bind=engine)
app=FastAPI(title="Daily work",version="1.0.0",description="Student productivity application")
for r in (auth.router,tasks.router,schedules.router,assistant.router,documents.router,admin.router,study.router): app.include_router(r)
static=Path(__file__).resolve().parent.parent/"web"
app.mount("/static",StaticFiles(directory=static),name="static")
@app.get("/",include_in_schema=False)
def home():return FileResponse(static/"index.html")
@app.get("/health")
def health():return {"status":"healthy"}
