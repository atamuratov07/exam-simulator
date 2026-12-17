import re
from collections.abc import Collection, Mapping
from decimal import Decimal
from typing import assert_never

from app.attempts.schemas import Answer, ChoiceAnswer
from app.exams.schemas import (
    COORDINATE,
    LETTERS,
    CoordinateAnswer,
    NumberAnswer,
    PerItem,
    Scoring,
    SetAnswer,
    TextAnswer,
    TimeAnswer,
)

# Turned comma, both single quotes, modifier apostrophe, backtick and prime.
APOSTROPHES = str.maketrans(dict.fromkeys("\u02bb\u2018\u2019\u02bc`\u2032", "'"))
DASHES = str.maketrans(dict.fromkeys("\u2212\u2013\u2014", "-"))  # minus, en, em dash
SUPERSCRIPTS = str.maketrans({"²": "2", "³": "3"})
NUMBER = re.compile(r"[+-]?\d+(?:[.,]\d+)?")
TIME = re.compile(r"(\d{1,2})\s*[:.]\s*(\d{2})")
TYPED_COORDINATE = re.compile(
    r"(\d{1,3})\s*°?\s*(?:(\d{1,2})\s*'?)?\s*([NSEW])", re.IGNORECASE
)
SET_SEPARATOR = re.compile(r"[\s,;]va\s|[,;]", re.IGNORECASE)


def accepts(key: Answer, value: str) -> bool:
    match key:
        case ChoiceAnswer():
            return value in LETTERS[: key.count]
        case (
            NumberAnswer()
            | TimeAnswer()
            | CoordinateAnswer()
            | SetAnswer()
            | TextAnswer()
        ):
            return True  # any text; the request limits its length
        case _:
            assert_never(key)


def is_correct(key: Answer, value: str | None) -> bool:
    if value is None or not value.strip():
        return False
    match key:
        case ChoiceAnswer():
            return value.strip().upper() == key.letter
        case NumberAnswer():
            number = parse_number(value, key.unit)
            return number is not None and abs(number - key.value) <= key.tolerance
        case TimeAnswer():
            typed = parse_time(value)
            return typed is not None and typed == parse_time(key.value)
        case CoordinateAnswer():
            typed = parse_coordinate(value)
            return typed is not None and typed == parse_coordinate(key.value)
        case SetAnswer():
            # An item may itself contain "va", so the key is split like the answer.
            items = split_set(",".join(key.value), spaced=True)
            spaced = any(" " in normalize(v) for v in key.value)
            return split_set(value, spaced=spaced) == items
        case TextAnswer():
            typed = normalize(value)
            return typed in {normalize(a) for a in key.accept} and typed not in {
                normalize(r) for r in key.reject
            }
        case _:
            assert_never(key)


def expected(key: Answer) -> str:
    match key:
        case ChoiceAnswer():
            return key.letter
        case NumberAnswer():
            text = str(key.value)
            if key.tolerance:
                text += f" ± {key.tolerance}"
            return text if key.unit is None else f"{text} {key.unit}"
        case TimeAnswer() | CoordinateAnswer():
            return key.value
        case SetAnswer():
            return ", ".join(key.value)
        case TextAnswer():
            return key.accept[0]
        case _:
            assert_never(key)


def normalize(text: str) -> str:
    text = text.translate(APOSTROPHES).casefold()
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\s*-+\s*", "-", text)
    return text.rstrip(".,;:!?… ")


def parse_number(text: str, unit: str | None) -> Decimal | None:
    # Spaces go first: they separate thousands and may stand between number and unit.
    compact = re.sub(r"\s+", "", text.translate(DASHES).translate(SUPERSCRIPTS))
    compact = compact.casefold()
    if unit is not None:
        unit = re.sub(r"\s+", "", unit.translate(SUPERSCRIPTS)).casefold()
        compact = compact.removesuffix(unit)
    compact = compact.rstrip(".")
    if not NUMBER.fullmatch(compact):
        return None
    return Decimal(compact.replace(",", "."))


def parse_time(text: str) -> tuple[int, int] | None:
    match = TIME.fullmatch(text.strip())
    if match is None:
        return None
    hours, minutes = int(match[1]), int(match[2])
    return (hours, minutes) if hours < 24 and minutes < 60 else None


def parse_coordinate(text: str) -> tuple[int, int, str] | None:
    text = text.translate(APOSTROPHES).strip()
    match = COORDINATE.fullmatch(text) or TYPED_COORDINATE.fullmatch(text)
    if match is None:
        return None
    return int(match[1]), int(match[2] or 0), match[3].upper()


def split_set(text: str, *, spaced: bool) -> set[str]:
    parts = SET_SEPARATOR.split(text)
    if len(parts) == 1 and not spaced:
        parts = text.split()
    return {normalize(p) for p in parts} - {""}


def score(scoring: Scoring, results: Mapping[str, bool]) -> int:
    match scoring:
        case PerItem():
            return sum(results.values())
        case _:
            assert_never(scoring)


def max_score(scoring: Scoring, units: Collection[str]) -> int:
    match scoring:
        case PerItem():
            return len(units)
        case _:
            assert_never(scoring)
