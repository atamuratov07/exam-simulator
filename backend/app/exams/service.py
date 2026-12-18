from dataclasses import dataclass
from datetime import datetime
from typing import Any, assert_never

from pydantic import BaseModel
from sqlalchemy import delete, exists, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.exams.images import StoredImage
from app.exams.loader import LoadedTest
from app.exams.models import Exam, Question, QuestionKind, Subject, Test, Topic
from app.exams.schemas import Choices, Language, Matching, Names, SingleChoice, Written


@dataclass(frozen=True)
class ImportResult:
    test_id: int
    created: bool
    questions: int


class TestSummary(BaseModel):
    __test__ = False  # not a pytest test class

    id: int
    exam: Names
    subject: Names
    title: str
    source: str | None
    language: Language
    duration_minutes: int
    question_count: int
    channels: list[str]


async def list_tests(db: AsyncSession) -> list[TestSummary]:
    counts = (
        select(Question.test_id, func.count().label("questions"))
        .group_by(Question.test_id)
        .subquery()
    )
    rows = await db.execute(
        select(Test, Exam.name, Subject.name, counts.c.questions)
        .join(Subject, Test.subject_id == Subject.id)
        .join(Exam, Subject.exam_id == Exam.id)
        .join(counts, counts.c.test_id == Test.id)
        .order_by(Exam.slug, Subject.slug, Test.slug.desc())
    )
    return [
        TestSummary(
            id=test.id,
            exam=Names.model_validate(exam),
            subject=Names.model_validate(subject),
            title=test.title,
            source=test.source,
            language=test.language,
            duration_minutes=test.duration_minutes,
            question_count=questions,
            channels=test.channels,
        )
        for test, exam, subject, questions in rows
    ]


@dataclass(frozen=True)
class QuestionRow:
    slug: str
    kind: QuestionKind
    group_slug: str | None
    topic: str
    content: dict[str, Any]
    key: dict[str, Any]


async def import_test(
    db: AsyncSession,
    loaded: LoadedTest,
    images: dict[str, StoredImage],
    *,
    now: datetime,
) -> ImportResult:
    test = loaded.test

    exam = loaded.exam
    exam_id = await upsert(
        db,
        Exam,
        ["slug"],
        slug=test.exam,
        name=exam.name.model_dump(),
        scale=None if exam.scale is None else exam.scale.model_dump(),
        published=None if exam.published is None else exam.published.model_dump(),
    )
    subject_id = await upsert(
        db,
        Subject,
        ["exam_id", "slug"],
        exam_id=exam_id,
        slug=test.subject,
        name=loaded.topics.name.model_dump(),
    )

    topic_ids: dict[str, int] = {}
    for position, topic in enumerate(loaded.topics.topics, 1):
        topic_ids[topic.slug] = await upsert(
            db,
            Topic,
            ["subject_id", "slug"],
            subject_id=subject_id,
            slug=topic.slug,
            name=topic.name.model_dump(),
            scope=topic.scope,
            position=position,
        )

    existing = await db.scalar(
        select(Test.id).where(Test.subject_id == subject_id, Test.slug == test.slug)
    )
    test_id = await upsert(
        db,
        Test,
        ["subject_id", "slug"],
        insert_only={"created_at": now},
        subject_id=subject_id,
        slug=test.slug,
        title=test.title,
        source=test.source,
        language=test.language,
        duration_minutes=test.duration_minutes,
        scoring=test.scoring.model_dump(),
        channels=test.channels,
        imported_at=now,
    )

    # Attempts keep their own copy of the questions, so replacing them changes no result.
    await db.execute(delete(Question).where(Question.test_id == test_id))
    rows = question_rows(loaded, images)
    db.add_all(
        Question(
            test_id=test_id,
            slug=row.slug,
            position=position,
            kind=row.kind,
            group_slug=row.group_slug,
            topic_id=topic_ids[row.topic],
            content=row.content,
            key=row.key,
        )
        for position, row in enumerate(rows, 1)
    )
    await db.flush()

    # A topic dropped from the list goes once no test uses it any more.
    await db.execute(
        delete(Topic).where(
            Topic.subject_id == subject_id,
            Topic.slug.not_in(list(topic_ids)),
            ~exists().where(Question.topic_id == Topic.id),
        )
    )

    await db.commit()
    return ImportResult(test_id, existing is None, len(rows))


async def upsert(
    db: AsyncSession,
    model: type[Exam | Subject | Topic | Test],
    unique: list[str],
    *,
    insert_only: dict[str, object] | None = None,
    **values: object,
) -> int:
    changed = {k: v for k, v in values.items() if k not in unique}
    statement = (
        insert(model)
        .values(**values, **(insert_only or {}))
        .on_conflict_do_update(index_elements=unique, set_=changed)
        .returning(model.id)
    )
    return (await db.execute(statement)).scalar_one()


def question_rows(
    loaded: LoadedTest, images: dict[str, StoredImage]
) -> list[QuestionRow]:
    def image(path: str | None) -> dict[str, Any] | None:
        return None if path is None else images[path].model_dump()

    rows: list[QuestionRow] = []
    for item in loaded.test.items:
        match item:
            case SingleChoice():
                rows.append(
                    QuestionRow(
                        item.slug,
                        "single_choice",
                        None,
                        item.topic,
                        {
                            "prompt": item.prompt,
                            "image": image(item.image),
                            **choices(item),
                        },
                        {"answer": item.answer, "solution": item.solution},
                    )
                )
            case Matching():
                group = {
                    "intro": item.intro,
                    "image": image(item.image),
                    **choices(item),
                }
                rows.extend(
                    QuestionRow(
                        sub.slug,
                        "matching",
                        item.slug,
                        item.topic,
                        {**group, "prompt": sub.prompt},
                        {"answer": sub.answer, "solution": sub.solution},
                    )
                    for sub in item.items
                )
            case Written():
                rows.append(
                    QuestionRow(
                        item.slug,
                        "written",
                        None,
                        item.topic,
                        {
                            "prompt": item.prompt,
                            "image": image(item.image),
                            "parts": [
                                {"label": p.label, "prompt": p.prompt}
                                for p in item.parts
                            ],
                        },
                        {
                            "parts": [
                                {
                                    "label": p.label,
                                    "answer": p.answer.model_dump(mode="json"),
                                    "solution": p.solution,
                                }
                                for p in item.parts
                            ]
                        },
                    )
                )
            case _:
                assert_never(item)
    return rows


def choices(item: Choices) -> dict[str, Any]:
    if item.options is not None:
        return {"options": item.options}
    return {"option_count": item.option_count}
