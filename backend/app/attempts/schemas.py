from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.exams.images import StoredImage
from app.exams.schemas import (
    MAX_LABEL,
    MAX_SLUG,
    CoordinateAnswer,
    Language,
    Letter,
    Names,
    NumberAnswer,
    Scoring,
    SetAnswer,
    TextAnswer,
    TimeAnswer,
)

MAX_UNIT = MAX_SLUG + 1 + MAX_LABEL


def test_path(exam: str, subject: str, slug: str) -> str:
    return f"{exam}/{subject}/{slug}"


class TestCopy(BaseModel):
    __test__ = False  # not a pytest test class

    exam: str
    subject: str
    slug: str
    subject_name: Names
    title: str
    source: str | None
    language: Language
    duration_minutes: int
    scoring: Scoring

    @property
    def path(self) -> str:
        return test_path(self.exam, self.subject, self.slug)


class ShownQuestion(BaseModel):
    slug: str
    topic: str
    image: StoredImage | None


class ShownChoices(ShownQuestion):
    unit: str
    options: list[str] | None
    option_count: int


class SingleChoice(ShownChoices):
    kind: Literal["single_choice"]
    prompt: str | None


class Matching(ShownChoices):
    kind: Literal["matching"]
    group: str
    intro: str | None
    prompt: str


class Part(BaseModel):
    unit: str
    label: str
    prompt: str | None


class Written(ShownQuestion):
    kind: Literal["written"]
    prompt: str | None
    parts: list[Part]


type Shown = Annotated[SingleChoice | Matching | Written, Field(discriminator="kind")]


class ChoiceAnswer(BaseModel):
    kind: Literal["choice"]
    letter: Letter
    count: int


type Answer = Annotated[
    ChoiceAnswer
    | NumberAnswer
    | TimeAnswer
    | CoordinateAnswer
    | SetAnswer
    | TextAnswer,
    Field(discriminator="kind"),
]


class Key(BaseModel):
    topic: str
    answer: Answer
    solution: str | None


class AttemptCopy(BaseModel):
    test: TestCopy
    topics: dict[str, Names]
    questions: list[Shown]
    keys: dict[str, Key]


class Result(BaseModel):
    unit: str
    value: str | None
    correct: bool
    expected: str
    solution: str | None
