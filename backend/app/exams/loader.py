from dataclasses import dataclass
from pathlib import Path

from PIL import Image
from pydantic import BaseModel, ValidationError
from yaml.nodes import Node

from app.exams.errors import ContentError, LineError
from app.exams.schemas import (
    IMAGE_FORMATS,
    MAX_FILE_BYTES,
    ExamFile,
    Matching,
    TestFile,
    TopicsFile,
)
from app.exams.yaml_reader import locate, read_yaml


@dataclass(frozen=True)
class LoadedTest:
    test: TestFile
    exam: ExamFile
    topics: TopicsFile
    images: dict[str, Path]  # as written in the file -> where it is


def load_test(file: Path) -> LoadedTest:
    root, test = load(file, TestFile)
    folder = file.parent

    # The folder decides which topic list applies, so a misplaced file must not pass.
    if (folder.parent.name, folder.name) != (test.exam, test.subject):
        expected = f"{test.exam}/{test.subject}/"
        message = f"A test of this exam and subject belongs in a folder {expected}"
        raise ContentError(
            file, [LineError(locate(root, ("exam",))[0], "", "wrong_folder", message)]
        )

    _, exam = load(folder.parent / "exam.yaml", ExamFile)
    _, topics = load(folder / "topics.yaml", TopicsFile)

    errors: list[LineError] = []
    known = {t.slug for t in topics.topics}
    images: dict[str, Path] = {}
    slugs: set[str] = set()

    def unique(slug: str, loc: tuple[int | str, ...]) -> None:
        if slug in slugs:
            line, path = locate(root, loc)
            errors.append(
                LineError(line, path, "duplicate_slug", f"{slug} is used twice")
            )
        slugs.add(slug)

    for i, item in enumerate(test.items):
        unique(item.slug, ("items", i, "slug"))
        if isinstance(item, Matching):
            for j, sub in enumerate(item.items):
                unique(sub.slug, ("items", i, "items", j, "slug"))
        if item.topic not in known:
            line, path = locate(root, ("items", i, "topic"))
            errors.append(
                LineError(
                    line, path, "unknown_topic", f"{item.topic} is not in topics.yaml"
                )
            )
        if item.image is not None:
            found, problem = find_image(folder, item.image)
            if problem is not None:
                line, path = locate(root, ("items", i, "image"))
                errors.append(LineError(line, path, "bad_image", problem))
            elif found is not None:
                images[item.image] = found
    if errors:
        raise ContentError(file, sorted(errors, key=lambda e: e.line or 0))

    return LoadedTest(test, exam, topics, images)


def find_image(folder: Path, written: str) -> tuple[Path | None, str | None]:
    path = (folder / written).resolve()
    # The schema already refuses `..`; this catches a symbolic link pointing elsewhere.
    if not path.is_relative_to(folder.resolve()):
        return None, "The image must be inside this test's folder"
    if not path.is_file():
        return None, "No such image file"
    try:
        with Image.open(path) as image:
            image_format = image.format
            image.verify()
    except (OSError, Image.DecompressionBombError):
        return None, "This file is not a readable image"
    if image_format not in IMAGE_FORMATS:
        return None, f"Use PNG, JPEG or WebP, not {image_format}"
    return path, None


def load[M: BaseModel](file: Path, schema: type[M]) -> tuple[Node, M]:
    root, data = read_yaml(file, read_text(file))
    try:
        return root, schema.model_validate(data)
    except ValidationError as e:
        errors: list[LineError] = []
        for error in e.errors(include_url=False):
            line, path = locate(root, error["loc"])
            errors.append(LineError(line, path, error["type"], error["msg"]))
        raise ContentError(file, sorted(errors, key=lambda e: e.line or 0)) from e


def read_text(file: Path) -> str:
    try:
        with file.open("rb") as f:
            raw = f.read(MAX_FILE_BYTES + 1)
    except OSError as e:
        raise ContentError(
            file, [LineError(None, "", "unreadable", e.strerror or str(e))]
        ) from e
    if len(raw) > MAX_FILE_BYTES:
        message = f"The file is larger than {MAX_FILE_BYTES // 1024} KB"
        raise ContentError(file, [LineError(None, "", "too_large", message)])
    try:
        # utf-8-sig drops the byte order mark some Windows editors add.
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError as e:
        message = "The file is not UTF-8 text; save it as UTF-8"
        raise ContentError(file, [LineError(None, "", "not_utf8", message)]) from e
