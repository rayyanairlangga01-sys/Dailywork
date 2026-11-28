from pydantic import BaseModel, Field
from datetime import date
class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str
    password: str = Field(min_length=8)
class LoginIn(BaseModel):
    email: str
    password: str
class ProfileIn(BaseModel):
    name: str
    student_id: str | None = None
    program: str | None = None
class TaskIn(BaseModel):
    title: str
    description: str = ""
    due_date: date | None = None
    priority: str = "medium"
    status: str = "pending"
    drive_url: str | None = None
class ScheduleIn(BaseModel):
    course: str
    lecturer: str = ""
    weekday: int = Field(ge=0, le=6)
    start_time: str
    end_time: str
    room: str = ""
