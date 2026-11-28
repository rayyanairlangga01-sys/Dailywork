from pydantic import BaseModel, Field, field_validator, model_validator
from datetime import date
import re
from urllib.parse import urlparse

class RegisterIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Name must contain at least 2 characters")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address")
        return value

class LoginIn(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)

class ProfileIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    student_id: str | None = Field(default=None, max_length=80)
    program: str | None = Field(default=None, max_length=120)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Name must contain at least 2 characters")
        return value

class TaskIn(BaseModel):
    title: str = Field(min_length=1, max_length=240)
    description: str = Field(default="", max_length=10000)
    due_date: date | None = None
    priority: str = "medium"
    status: str = "pending"
    drive_url: str | None = Field(default=None, max_length=1000)

    @field_validator("title")
    @classmethod
    def clean_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Task title cannot be blank")
        return value

    @field_validator("priority")
    @classmethod
    def valid_priority(cls, value: str) -> str:
        if value not in {"low", "medium", "high"}:
            raise ValueError("Priority must be low, medium, or high")
        return value

    @field_validator("status")
    @classmethod
    def valid_status(cls, value: str) -> str:
        if value not in {"pending", "in_progress", "done"}:
            raise ValueError("Status must be pending, in_progress, or done")
        return value

    @field_validator("drive_url")
    @classmethod
    def valid_drive_url(cls, value: str | None) -> str | None:
        if value is None or value.strip() == "":
            return None
        value = value.strip()
        try:
            parsed = urlparse(value)
            # Accessing .port also validates that an explicit port is numeric
            # and within the allowed TCP port range.
            _ = parsed.port
        except ValueError as exc:
            raise ValueError("Link must be a valid http or https URL") from exc
        if (
            parsed.scheme not in {"https", "http"}
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise ValueError("Link must be a valid http or https URL without credentials")
        return value

class ScheduleIn(BaseModel):
    course: str = Field(min_length=1, max_length=200)
    lecturer: str = Field(default="", max_length=200)
    weekday: int = Field(ge=0, le=6)
    start_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    end_time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    room: str = Field(default="", max_length=100)

    @field_validator("course")
    @classmethod
    def clean_course(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Course name cannot be blank")
        return value

    @model_validator(mode="after")
    def validate_time_range(self):
        if self.end_time <= self.start_time:
            raise ValueError("End time must be later than start time")
        return self


class NoteIn(BaseModel):
    course: str = Field(default="", max_length=200)
    title: str = Field(min_length=1, max_length=240)
    content: str = Field(default="", max_length=50000)

    @field_validator("title")
    @classmethod
    def clean_note_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Note title cannot be blank")
        return value

    @field_validator("course")
    @classmethod
    def clean_note_course(cls, value: str) -> str:
        return value.strip()

class StudyPlanIn(BaseModel):
    name: str = Field(min_length=1, max_length=240)
    target_date: date | None = None
    subjects: list[str] = Field(min_length=1, max_length=12)
    daily_minutes: int = Field(default=60, ge=15, le=600)

    @field_validator("name")
    @classmethod
    def clean_plan_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Plan name cannot be blank")
        return value

    @field_validator("target_date")
    @classmethod
    def valid_target_date(cls, value: date | None) -> date | None:
        if value is None:
            return None
        from app.timeutils import local_today
        today = local_today()
        if value < today:
            raise ValueError("Target date must be today or in the future")
        if (value - today).days > 180:
            raise ValueError("Study plans are limited to 180 days")
        return value

    @field_validator("subjects")
    @classmethod
    def clean_subjects(cls, values: list[str]) -> list[str]:
        clean = [item.strip() for item in values if item.strip()]
        if not clean:
            raise ValueError("Add at least one subject")
        if len(clean) > 12:
            raise ValueError("Maximum 12 subjects")
        if any(len(item) > 120 for item in clean):
            raise ValueError("Each subject must be 120 characters or fewer")
        return clean


class PasswordChangeIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

class PasswordResetRequestIn(BaseModel):
    email: str = Field(min_length=5, max_length=255)

    @field_validator("email")
    @classmethod
    def normalize_reset_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address")
        return value


class PasswordResetIn(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    new_password: str = Field(min_length=8, max_length=128)


class AccountDeleteIn(BaseModel):
    password: str = Field(min_length=1, max_length=128)
