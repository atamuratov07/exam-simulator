"""Imports every model, so Base.metadata knows every table. Entry points (main, cli,
migrations, tests) import this module; feature code imports models from its feature."""

from app.attempts.models import Attempt, AttemptAnswer
from app.auth.models import Identity, User, UserSession
from app.core.base import Base
from app.events.models import Event
from app.exams.models import Exam, Question, Subject, Test, Topic
from app.grades.models import Calibration

__all__ = [
    "Attempt",
    "AttemptAnswer",
    "Base",
    "Calibration",
    "Event",
    "Exam",
    "Identity",
    "Question",
    "Subject",
    "Test",
    "Topic",
    "User",
    "UserSession",
]
