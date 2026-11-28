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

def test_study_plan_target_date_must_be_future_and_limited():
    with pytest.raises(ValidationError):
        StudyPlanIn(name="Plan", subjects=["Math"], target_date=date.today()-timedelta(days=1))
    with pytest.raises(ValidationError):
        StudyPlanIn(name="Plan", subjects=["Math"], target_date=date.today()+timedelta(days=181))


def test_study_plan_includes_target_date():
    from app.routers.study import build_plan
    target = date.today() + timedelta(days=2)
    sessions = build_plan("Plan", target, ["Math"], 30, [])
    assert len(sessions) == 3
    assert sessions[-1]["date"] == target.isoformat()
