import io
import random
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

import pytest
from PIL import Image, ImageDraw
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import ROOT_DIR
from app.exams import images
from app.exams.loader import load_test
from app.exams.models import Question, Test, Topic
from app.exams.service import import_test

NOW = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)

TOPIC = '  - {{ slug: {0}, name: {{ uz: "{0}", ru: "{0}" }}, scope: "{0}." }}\n'


def write_topics(folder: Path, *slugs: str) -> None:
    text = 'name: { uz: "Geografiya", ru: "География" }\ntopics:\n'
    (folder / "topics.yaml").write_text(text + "".join(TOPIC.format(s) for s in slugs))


def keys(value: object) -> set[str]:
    if isinstance(value, dict):
        mapping = cast(dict[str, object], value)
        return set(mapping) | {k for v in mapping.values() for k in keys(v)}
    if isinstance(value, list):
        return {k for v in cast(list[object], value) for k in keys(v)}
    return set()


@pytest.mark.anyio
async def test_reimporting_replaces_questions_and_drops_unused_topics(
    db: AsyncSession, tmp_path: Path
) -> None:
    shutil.copytree(ROOT_DIR / "content" / "example", tmp_path / "example")
    folder = tmp_path / "example" / "geography"
    write_topics(folder, "climate", "hydrosphere", "maps", "glaciers")
    sample = folder / "sample.yaml"
    other = folder / "other.yaml"
    other.write_text(sample.read_text().replace("slug: sample", "slug: other"))
    loaded = load_test(sample)
    hashes = {
        path: images.StoredImage(hash=f"hash-{i}", width=800, height=600)
        for i, path in enumerate(loaded.images)
    }
    await import_test(db, load_test(other), hashes, now=NOW)

    first = await import_test(db, loaded, hashes, now=NOW)
    rows = (
        await db.scalars(
            select(Question)
            .where(Question.test_id == first.test_id)
            .order_by(Question.position)
        )
    ).all()

    assert first.created and first.questions == len(rows) == 8
    assert [r.slug for r in rows] == [f"q0{i}" for i in range(1, 9)]
    matching = [r for r in rows if r.kind == "matching"]
    assert [r.group_slug for r in matching] == ["climate-belts"] * 2
    assert matching[0].content["options"] == matching[1].content["options"]
    assert rows[1].content["image"] == hashes["sample/q02.png"].model_dump()
    # What students see before submitting never holds an answer or a solution.
    hidden = {"answer", "accept", "value", "solution"}
    assert all(keys(r.content).isdisjoint(hidden) for r in rows)

    text = sample.read_text()
    text = text[: text.index("  - slug: q08")].replace(
        "topic: hydrosphere", "topic: maps"
    )
    sample.write_text(text.replace('title: "Sample test"', 'title: "Revised"'))
    write_topics(folder, "maps", "climate")
    second = await import_test(db, load_test(sample), hashes, now=NOW)

    assert (second.test_id, second.created, second.questions) == (
        first.test_id,
        False,
        7,
    )
    assert (
        await db.scalar(select(Test.title).where(Test.id == first.test_id)) == "Revised"
    )
    topics = await db.execute(select(Topic.slug, Topic.position).order_by(Topic.slug))
    # glaciers is used by no test and goes; hydrosphere stays while the other test uses it.
    assert [tuple(t) for t in topics] == [
        ("climate", 2),
        ("hydrosphere", 2),
        ("maps", 1),
    ]


def test_images_are_shrunk_encoded_by_kind_and_named_by_content(tmp_path: Path) -> None:
    drawing = tmp_path / "drawing.png"
    image = Image.new("RGB", (2400, 1200), "white")
    draw = ImageDraw.Draw(image)
    for x in range(0, 2400, 150):
        draw.line((x, 0, 2400 - x, 1200), fill="black", width=4)
    image.save(drawing)
    photo = tmp_path / "photo.png"
    noise = random.Random(1).randbytes(600 * 400 * 3)
    Image.frombytes("RGB", (600, 400), noise).save(photo)

    flat, noisy = images.convert(drawing), images.convert(photo)

    assert Image.open(io.BytesIO(flat.data)).size == (1200, 600)
    assert (flat.stored.width, flat.stored.height) == (1200, 600)
    assert flat.data[12:16] == b"VP8L"  # lossless
    assert noisy.data[12:16] == b"VP8 "  # lossy
    assert images.convert(drawing) == flat
    media = tmp_path / "media"
    assert images.save(media, flat)
    assert not images.save(media, flat)
    assert [p.name for p in media.iterdir()] == [f"{flat.stored.hash}.webp"]
    # nginx serves media as another user.
    assert (media / f"{flat.stored.hash}.webp").stat().st_mode & 0o004
