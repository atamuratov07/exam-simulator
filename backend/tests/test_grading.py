import pytest
from pydantic import TypeAdapter

from app.attempts.grading import accepts, expected, is_correct
from app.attempts.schemas import Answer, ChoiceAnswer
from app.exams.schemas import AnswerSpec

SPEC: TypeAdapter[AnswerSpec] = TypeAdapter(AnswerSpec)
AREA = SPEC.validate_python({"kind": "number", "value": "1200.5", "unit": "km²"})
NEAR = SPEC.validate_python({"kind": "number", "value": "-3", "tolerance": "0.5"})
B_OF_4 = ChoiceAnswer(kind="choice", letter="B", count=4)
C_OF_3 = ChoiceAnswer(kind="choice", letter="C", count=3)
TIME = SPEC.validate_python({"kind": "time", "value": "09:05"})
POINT = SPEC.validate_python({"kind": "coordinate", "value": "41°30' N"})
LAKES = SPEC.validate_python({"kind": "set", "value": ["I", "III"]})
RIVERS = SPEC.validate_python({"kind": "set", "value": ["Amu Darya", "Syr Darya"]})
COUNTRIES = SPEC.validate_python(
    {"kind": "set", "value": ["Bosniya va Gersegovina", "Serbiya"]}
)
CITY = SPEC.validate_python(
    {"kind": "text", "accept": ["Farg'ona", "Sankt-Peterburg"], "reject": ["Fargona"]}
)


@pytest.mark.parametrize(
    ("key", "typed", "correct"),
    [
        (B_OF_4, " b ", True),
        (B_OF_4, "C", False),
        (AREA, "1 200,5 km2", True),
        (AREA, "1200.5", True),
        (AREA, "1200.50 KM²", True),
        (AREA, "1200", False),
        (AREA, "1200.5 m²", False),
        (NEAR, "\u22123.4", True),  # a typographic minus
        (NEAR, "-2.4", False),
        (TIME, "9:05", True),
        (TIME, "9.05", True),
        (TIME, "9:50", False),
        (TIME, "24:00", False),
        (POINT, "41°30\u2032N", True),  # a prime for minutes
        (POINT, "41 30 n", True),
        (POINT, "41°N", False),
        (POINT, "41°30' S", False),
        (LAKES, "III, I", True),
        (LAKES, "i iii", True),
        (LAKES, "I, II, III", False),
        (COUNTRIES, "Serbiya va Bosniya va Gersegovina", True),
        (RIVERS, "syr darya; Amu Darya", True),
        (RIVERS, "Amu Darya Syr Darya", False),
        (CITY, "farg\u2018ona.", True),  # Uzbek o' typed with a quotation mark
        (CITY, "Sankt - Peterburg", True),
        (CITY, "Fargona", False),
        (CITY, "", False),
    ],
)
def test_answer_kinds_grade_what_students_type(
    key: Answer, typed: str, correct: bool
) -> None:
    assert is_correct(key, typed) is correct


def test_only_letters_of_the_question_can_be_saved_and_expected_reads_naturally() -> (
    None
):
    assert accepts(C_OF_3, "C") and not accepts(C_OF_3, "D")
    assert accepts(TIME, "whatever the student types")
    assert expected(AREA) == "1200.5 km²"
    assert expected(NEAR) == "-3 ± 0.5"
    assert expected(LAKES) == "I, III"
    assert expected(CITY) == "Farg'ona"
