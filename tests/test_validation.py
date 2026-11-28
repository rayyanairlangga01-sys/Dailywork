import pytest
from pydantic import ValidationError
from app.schemas import RegisterIn, TaskIn, ScheduleIn, ProfileIn

def test_register_normalizes_email_and_name():
    payload = RegisterIn(name="  Rayyan  ", email=" RAYYAN@example.com ", password="password123")
    assert payload.name == "Rayyan"
    assert payload.email == "rayyan@example.com"

@pytest.mark.parametrize("email", ["invalid", "missing-at.example", "x@y"])
def test_register_rejects_invalid_email(email):
    with pytest.raises(ValidationError):
        RegisterIn(name="Student", email=email, password="password123")

def test_register_rejects_long_password():
    with pytest.raises(ValidationError):
        RegisterIn(name="Student", email="s@example.com", password="x" * 129)

def test_task_trims_title_and_accepts_valid_values():
    payload = TaskIn(title="  Essay  ", priority="high", status="in_progress")
    assert payload.title == "Essay"
    assert payload.priority == "high"
    assert payload.status == "in_progress"

@pytest.mark.parametrize("priority", ["urgent", "HIGH", ""])
def test_task_rejects_unknown_priority(priority):
    with pytest.raises(ValidationError):
        TaskIn(title="Task", priority=priority)

@pytest.mark.parametrize("status", ["started", "complete", ""])
def test_task_rejects_unknown_status(status):
    with pytest.raises(ValidationError):
        TaskIn(title="Task", status=status)

def test_task_rejects_blank_title_and_unsafe_link():
    with pytest.raises(ValidationError):
        TaskIn(title="   ")
    with pytest.raises(ValidationError):
        TaskIn(title="Task", drive_url="javascript:alert(1)")

def test_schedule_time_format_is_validated():
    ScheduleIn(course="Calculus", weekday=0, start_time="08:30", end_time="10:00")
    with pytest.raises(ValidationError):
        ScheduleIn(course="Calculus", weekday=0, start_time="8:30", end_time="25:00")

def test_profile_name_is_trimmed():
    assert ProfileIn(name="  Student ").name == "Student"

def test_schedule_rejects_nonpositive_time_range():
    with pytest.raises(ValidationError):
        ScheduleIn(course="Physics", weekday=1, start_time="10:00", end_time="10:00")
    with pytest.raises(ValidationError):
        ScheduleIn(course="Physics", weekday=1, start_time="11:00", end_time="10:00")

def test_schedule_course_is_trimmed():
    schedule = ScheduleIn(course="  Physics  ", weekday=1, start_time="09:00", end_time="10:00")
    assert schedule.course == "Physics"

def test_drive_link_requires_hostname():
    with pytest.raises(ValidationError):
        TaskIn(title="Task", drive_url="https://")
