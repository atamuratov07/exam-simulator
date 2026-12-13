"""Level 1: reading test files, with no database. Line numbers are 1-based."""

from pathlib import Path

import pytest
from PIL import Image

from app.core.config import ROOT_DIR
from app.exams.errors import ContentError
from app.exams.loader import load_test
from app.exams.schemas import TextAnswer, TimeAnswer, Written

HEADER = """\
exam: ex
subject: geo
slug: t1
title: "Test"
language: en
duration_minutes: 60
scoring: per_item
items:
"""


def write_test(root: Path, items: str, folder: str = "ex/geo") -> Path:
    (root / "ex").mkdir()
    (root / "ex" / "exam.yaml").write_text('name: { uz: "Imtihon", ru: "Экзамен" }\n')
    (root / folder).mkdir(parents=True, exist_ok=True)
    (root / folder / "topics.yaml").write_text(
        'name: { uz: "Geo", ru: "Гео" }\n'
        'topics:\n  - { slug: maps, name: { uz: "Xarita", ru: "Карта" }, scope: "Maps." }\n'
    )
    file = root / folder / "t1.yaml"
    file.write_text(HEADER + items)
    return file


def errors(file: Path) -> list[tuple[int | None, str, str]]:
    with pytest.raises(ContentError) as raised:
        load_test(file)
    return [(e.line, e.path, e.type) for e in raised.value.errors]


def test_the_committed_example_passes() -> None:
    loaded = load_test(ROOT_DIR / "content" / "example" / "geography" / "sample.yaml")

    assert loaded.test.question_count == 8
    assert len(loaded.images) == 2
    assert {t.slug for t in loaded.topics.topics} >= {
        i.topic for i in loaded.test.items
    }


def test_yaml_values_stay_as_written(tmp_path: Path) -> None:
    file = write_test(
        tmp_path,
        """\
  - slug: q1
    kind: written
    topic: maps
    prompt: Times and words
    parts:
      - label: a
        answer: { kind: time, value: 19:30 }
      - label: b
        answer: { kind: text, accept: [no, 1e5, 0012] }
""",
    )
    [question] = load_test(file).test.items
    assert isinstance(question, Written)
    time, text = (p.answer for p in question.parts)

    assert isinstance(time, TimeAnswer) and time.value == "19:30"
    assert isinstance(text, TextAnswer) and text.accept == ["no", "1e5", "0012"]


def test_schema_errors_point_at_their_lines(tmp_path: Path) -> None:
    file = write_test(
        tmp_path,
        """\
  - slug: q1
    kind: single_choice
    topic: maps
    prompt: "?"
    options: [a, b]
    answer: D
  - slug: q2
    kind: written
    topic: maps
    prompt: "?"
    image: ../outside.png
    options: [a, b]
    parts:
      - label: a
        answer: { kind: coordinate, value: "95° N" }
  - slug: q3
    kind: single_choice
    topic: maps
    options: [a, b]
    option_count: 2
    answer: A
""",
    )

    assert errors(file) == [
        (14, "items[0].answer", "answer_out_of_range"),
        (19, "items[1].image", "bad_image_path"),
        (20, "items[1].options", "extra_forbidden"),  # another variant's field
        (23, "items[1].parts[0].answer.value", "bad_coordinate"),
        (24, "items[2]", "options_or_count"),
    ]


def test_cross_checks_run_once_the_schema_passes(tmp_path: Path) -> None:
    file = write_test(
        tmp_path,
        """\
  - slug: q1
    kind: single_choice
    topic: climate
    image: t1/missing.png
    options: [a, b]
    answer: A
  - slug: maps-group
    kind: matching
    topic: maps
    image: t1/link.png
    options: [a, b]
    items:
      - { slug: q1, prompt: "x", answer: B }
""",
    )
    outside = tmp_path / "outside.png"
    Image.new("RGB", (4, 4)).save(outside)
    (file.parent / "t1").mkdir()
    (file.parent / "t1" / "link.png").symlink_to(outside)

    assert errors(file) == [
        (11, "items[0].topic", "unknown_topic"),
        (12, "items[0].image", "bad_image"),
        (18, "items[1].image", "bad_image"),  # a link out of the test's folder
        (21, "items[1].items[0].slug", "duplicate_slug"),
    ]


@pytest.mark.parametrize(
    ("scale", "published", "expected"),
    [
        (
            '{ max: 75, grades: { "A": 65, "A+": 70 } }',
            '{ candidates: 100, at_least: { "A": 10 } }',
            [(2, "scale", "grades_order"), (3, "published.at_least", "too_short")],
        ),
        (
            '{ max: 60, grades: { "A": 65, "C": 46 } }',
            '{ candidates: 100, at_least: { "A": 10, "C": 100 } }',
            [(2, "scale", "grades_order"), (3, "published", "count_too_high")],
        ),
        (
            '{ max: 75, grades: { "A": 65, "C": 46 } }',
            '{ candidates: 100, at_least: { "A": 10, "B": 50 } }',
            [(3, "published", "unknown_grade")],
        ),
        (
            '{ max: 75, grades: { "A": 65, "C": 46 } }',
            '{ candidates: 100, at_least: { "C": 10, "A": 50 } }',
            [(3, "published", "published_order")],
        ),
        (
            None,
            '{ candidates: 100, at_least: { "A": 10, "C": 50 } }',
            [(2, "published", "published_without_scale")],
        ),
    ],
)
def test_scale_and_published_results_are_checked(
    tmp_path: Path,
    scale: str | None,
    published: str,
    expected: list[tuple[int, str, str]],
) -> None:
    file = write_test(
        tmp_path,
        "  - { slug: q1, kind: single_choice, topic: maps, prompt: x, options: [a, b], answer: A }\n",
    )
    exam = 'name: { uz: "Imtihon", ru: "Экзамен" }\n'
    if scale is not None:
        exam += f"scale: {scale}\n"
    (tmp_path / "ex" / "exam.yaml").write_text(exam + f"published: {published}\n")

    assert errors(file) == expected


def test_a_test_must_sit_in_its_exam_and_subject_folder(tmp_path: Path) -> None:
    file = write_test(
        tmp_path,
        "  - { slug: q1, kind: written, topic: maps, prompt: x, parts: [{ label: a, answer: { kind: set, value: [I] } }] }\n",
        "ex/history",
    )

    assert errors(file) == [(1, "", "wrong_folder")]


def test_aliases_and_duplicate_keys_are_refused(tmp_path: Path) -> None:
    file = write_test(tmp_path, "  - &q { slug: q1 }\n  - *q\n")
    assert errors(file) == [(9, "", "yaml_alias")]

    file.write_text(HEADER.replace("slug: t1\n", "slug: t1\nslug: t2\n") + "  - {}\n")
    assert errors(file) == [(4, "slug", "duplicate_key")]
