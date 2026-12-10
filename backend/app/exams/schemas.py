import re
from decimal import Decimal
from typing import Annotated, ClassVar, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError

LETTERS = "ABCDEF"
MIN_OPTIONS = 2
MAX_OPTIONS = len(LETTERS)
MIN_DURATION_MINUTES = 5
MAX_DURATION_MINUTES = 360
MAX_SLUG = 80
MAX_TITLE = 200
MAX_LABEL = 8
MAX_FILE_BYTES = 1024 * 1024
IMAGE_FORMATS = frozenset({"PNG", "JPEG", "WEBP"})
MAX_IMAGE_SIDE = 1200
MAX_ANSWER = 200  # characters a student may type into one written part

Language = Literal["uz", "ru", "en", "kaa"]
type Letter = Literal["A", "B", "C", "D", "E", "F"]

SLUG = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
TIME = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
COORDINATE = re.compile(r"(\d{1,3})°\s*(?:(\d{1,2})['\u2032]\s*)?([NSEW])")
IMAGE_PATH = re.compile(r"[\w.-]+(/[\w.-]+)*")


def empty_to_none(value: str | None) -> str | None:
    return value or None


def check_slug(slug: str) -> str:
    if not SLUG.fullmatch(slug):
        raise PydanticCustomError(
            "bad_slug",
            "Use lowercase Latin letters, digits and single hyphens, like 2026-10-23",
        )
    return slug


def check_image_path(path: str) -> str:
    if not IMAGE_PATH.fullmatch(path) or any(
        part in (".", "..") for part in path.split("/")
    ):
        raise PydanticCustomError(
            "bad_image_path",
            "Write the image's path relative to this file, with / and without ..",
        )
    return path


def check_time(value: str) -> str:
    if not TIME.fullmatch(value):
        raise PydanticCustomError("bad_time", "Write the time as HH:MM, like 19:30")
    return value


def check_coordinate(value: str) -> str:
    match = COORDINATE.fullmatch(value)
    if match:
        degrees, minutes, hemisphere = int(match[1]), int(match[2] or 0), match[3]
        if degrees <= (90 if hemisphere in "NS" else 180) and minutes < 60:
            return value
    raise PydanticCustomError(
        "bad_coordinate",
        "Write degrees, minutes and a hemisphere letter, like 42°30' E",
    )


def distinct[T](values: list[T]) -> list[T]:
    seen: set[T] = set()
    for value in values:
        if value in seen:
            raise PydanticCustomError(
                "duplicate", "{value} appears twice", {"value": value}
            )
        seen.add(value)
    return values


Text = Annotated[str, StringConstraints(min_length=1)]
OptionalText = Annotated[str | None, AfterValidator(empty_to_none)]
Slug = Annotated[
    str, StringConstraints(max_length=MAX_SLUG), AfterValidator(check_slug)
]
ImagePath = Annotated[str, AfterValidator(check_image_path)]


class Content(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(
        extra="forbid", str_strip_whitespace=True
    )


class Names(Content):
    uz: Text
    ru: Text


class ExamFile(Content):
    name: Names


class Topic(Content):
    slug: Slug
    name: Names
    scope: Text


class TopicsFile(Content):
    name: Names
    topics: Annotated[list[Topic], Field(min_length=1)]

    @model_validator(mode="after")
    def slugs_are_distinct(self) -> Self:
        distinct([t.slug for t in self.topics])
        return self


class Choices(Content):
    options: Annotated[
        list[Text] | None,
        Field(min_length=MIN_OPTIONS, max_length=MAX_OPTIONS),
        AfterValidator(lambda v: v and distinct(v)),
    ] = None
    option_count: Annotated[int | None, Field(ge=MIN_OPTIONS, le=MAX_OPTIONS)] = None

    @model_validator(mode="after")
    def options_or_count(self) -> Self:
        if (self.options is None) == (self.option_count is None):
            raise PydanticCustomError(
                "options_or_count", "Write either options or option_count"
            )
        return self

    @property
    def count(self) -> int:
        return len(self.options) if self.options is not None else self.option_count or 0


def in_range(answer: str, count: int | None) -> None:
    if count is not None and LETTERS.index(answer) >= count:
        raise PydanticCustomError(
            "answer_out_of_range",
            "Answer {answer} is out of range: there are {count} options",
            {"answer": answer, "count": count},
        )


def count_so_far(info: ValidationInfo) -> int | None:
    options: list[str] | None = info.data.get("options")
    count: int | None = info.data.get("option_count")
    return len(options) if options is not None else count


class Item(Content):
    slug: Slug
    topic: Slug
    image: ImagePath | None = None


def needs_prompt_or_image(prompt: str | None, image: str | None) -> None:
    if prompt is None and image is None:
        raise PydanticCustomError(
            "prompt_or_image", "A question needs a prompt, an image or both"
        )


class SingleChoice(Item, Choices):
    kind: Literal["single_choice"]
    prompt: OptionalText = None
    answer: Letter
    solution: OptionalText = None

    @field_validator("answer")
    @classmethod
    def answer_is_an_option(cls, answer: Letter, info: ValidationInfo) -> Letter:
        in_range(answer, count_so_far(info))
        return answer

    @model_validator(mode="after")
    def has_prompt_or_image(self) -> Self:
        needs_prompt_or_image(self.prompt, self.image)
        return self


class MatchingItem(Content):
    slug: Slug
    prompt: Text
    answer: Letter
    solution: OptionalText = None


class Matching(Item, Choices):
    kind: Literal["matching"]
    intro: OptionalText = None
    items: Annotated[list[MatchingItem], Field(min_length=1)]

    @model_validator(mode="after")
    def answers_are_options(self) -> Self:
        for item in self.items:
            in_range(item.answer, self.count)
        return self


class NumberAnswer(Content):
    kind: Literal["number"]
    value: Decimal
    unit: OptionalText = None
    tolerance: Annotated[Decimal, Field(ge=0)] = Decimal(0)


class TimeAnswer(Content):
    kind: Literal["time"]
    value: Annotated[str, AfterValidator(check_time)]


class CoordinateAnswer(Content):
    kind: Literal["coordinate"]
    value: Annotated[str, AfterValidator(check_coordinate)]


class SetAnswer(Content):
    kind: Literal["set"]
    value: Annotated[list[Text], Field(min_length=1), AfterValidator(distinct)]


class TextAnswer(Content):
    kind: Literal["text"]
    accept: Annotated[list[Text], Field(min_length=1), AfterValidator(distinct)]
    reject: Annotated[list[Text], AfterValidator(distinct)] = []


type AnswerSpec = Annotated[
    NumberAnswer | TimeAnswer | CoordinateAnswer | SetAnswer | TextAnswer,
    Field(discriminator="kind"),
]


class Part(Content):
    label: Annotated[str, StringConstraints(min_length=1, max_length=MAX_LABEL)]
    prompt: OptionalText = None
    answer: AnswerSpec
    solution: OptionalText = None


class Written(Item):
    kind: Literal["written"]
    prompt: OptionalText = None
    parts: Annotated[list[Part], Field(min_length=1)]

    @model_validator(mode="after")
    def check(self) -> Self:
        needs_prompt_or_image(self.prompt, self.image)
        distinct([p.label for p in self.parts])
        return self


type Question = Annotated[
    SingleChoice | Matching | Written, Field(discriminator="kind")
]


class PerItem(Content):
    method: Literal["per_item"]


def method_name(value: object) -> object:
    return {"method": value} if isinstance(value, str) else value


type Scoring = Annotated[PerItem, BeforeValidator(method_name)]


class TestFile(Content):
    __test__ = False  # not a pytest test class

    exam: Slug
    subject: Slug
    slug: Slug
    title: Annotated[str, StringConstraints(min_length=1, max_length=MAX_TITLE)]
    source: OptionalText = None
    language: Language
    duration_minutes: Annotated[
        int, Field(ge=MIN_DURATION_MINUTES, le=MAX_DURATION_MINUTES)
    ]
    scoring: Scoring
    items: Annotated[list[Question], Field(min_length=1)]

    @property
    def question_count(self) -> int:
        return sum(len(i.items) if isinstance(i, Matching) else 1 for i in self.items)
