import pytest
from pydantic import ValidationError
from app.schemas import NoteIn, StudyPlanIn

def test_note_title_trim_and_limits():
    assert NoteIn(title="  Lecture notes ", content="notes").title == "Lecture notes"
    with pytest.raises(ValidationError):
        NoteIn(title="  ")

def test_study_plan_subjects_normalized():
    payload = StudyPlanIn(name=" Exam prep ", subjects=[" Math ", "Physics"], daily_minutes=90)
    assert payload.name == "Exam prep"
    assert payload.subjects == ["Math", "Physics"]

def test_study_plan_requires_subjects_and_minutes_in_range():
    with pytest.raises(ValidationError):
        StudyPlanIn(name="Plan", subjects=[" "])
    with pytest.raises(ValidationError):
        StudyPlanIn(name="Plan", subjects=["Math"], daily_minutes=5)

from datetime import date, timedelta
from app.timeutils import local_today

def test_study_plan_target_date_must_be_future_and_limited(monkeypatch):
    from app import timeutils
    monkeypatch.setattr(timeutils, "local_today", lambda: date(2026, 11, 28))
    with pytest.raises(ValidationError):
        StudyPlanIn(name="Plan", subjects=["Math"], target_date=date(2026, 11, 27))
    with pytest.raises(ValidationError):
        StudyPlanIn(name="Plan", subjects=["Math"], target_date=date(2027, 5, 28))
    assert StudyPlanIn(name="Plan", subjects=["Math"], target_date=date(2026, 11, 28)).target_date == date(2026, 11, 28)


def test_study_plan_includes_target_date(monkeypatch):
    from app import timeutils
    from app.routers.study import build_plan
    monkeypatch.setattr(timeutils, "local_today", lambda: date(2026, 11, 28))
    target = date(2026, 11, 30)
    sessions = build_plan("Plan", target, ["Math"], 30, [])
    assert len(sessions) == 3
    assert sessions[-1]["date"] == target.isoformat()
