from collections.abc import Iterator
from pathlib import Path
from typing import Protocol, cast

import yaml
from yaml.error import MarkedYAMLError
from yaml.events import CollectionEndEvent, CollectionStartEvent, Event, NodeEvent
from yaml.nodes import MappingNode, Node, ScalarNode, SequenceNode
from yaml.reader import ReaderError

from app.exams.errors import ContentError, LineError

# A valid test nests 6 levels (file, items, group, items, item, options).
MAX_DEPTH = 20

type Loc = tuple[int | str, ...]


class Mark(Protocol):
    line: int


def read_yaml(file: Path, text: str) -> tuple[Node, object]:
    try:
        check_events(file, text)
        # BaseLoader reads every scalar as a string, so `19:30`, `no` and `1e5` stay as written.
        loader = yaml.BaseLoader(text)
        try:
            root = loader.get_single_node()
            data = None if root is None else construct(loader, root)
        finally:
            loader.dispose()
    except yaml.YAMLError as e:
        raise ContentError(file, [from_yaml(text, e)]) from e

    if root is None:
        raise ContentError(file, [LineError(None, "", "empty", "The file is empty")])

    duplicates = [
        LineError(line(key.start_mark), path, "duplicate_key", "This key appears twice")
        for key, path in duplicate_keys(root, "")
    ]
    if duplicates:
        raise ContentError(file, duplicates)

    return root, data


def check_events(file: Path, text: str) -> None:
    depth = 0
    for event in events(text):
        if isinstance(event, NodeEvent) and event.anchor is not None:
            message = (
                "Anchors and aliases (& and *) are not allowed; write the value out"
            )
            raise ContentError(
                file, [LineError(line(event.start_mark), "", "yaml_alias", message)]
            )
        if isinstance(event, CollectionStartEvent):
            depth += 1
            if depth > MAX_DEPTH:
                raise ContentError(
                    file,
                    [
                        LineError(
                            line(event.start_mark), "", "too_deep", "Nested too deeply"
                        )
                    ],
                )
        elif isinstance(event, CollectionEndEvent):
            depth -= 1


def duplicate_keys(node: Node, path: str) -> Iterator[tuple[ScalarNode, str]]:
    if isinstance(node, MappingNode):
        seen: set[str] = set()
        for key, value in pairs(node):
            if not isinstance(key, ScalarNode):
                continue
            name = scalar(key)
            child = f"{path}.{name}" if path else name
            if name in seen:
                yield key, child
            seen.add(name)
            yield from duplicate_keys(value, child)
    elif isinstance(node, SequenceNode):
        for i, item in enumerate(items(node)):
            yield from duplicate_keys(item, f"{path}[{i}]")


def locate(root: Node, loc: Loc) -> tuple[int | None, str]:
    # Pydantic puts a discriminated union's tag into the location (items.0.written.parts):
    # parts that name no key in the file are skipped, except a missing field at the end.
    node: Node | None = root
    mark: Mark = root.start_mark
    path = ""
    for i, part in enumerate(loc):
        if isinstance(node, MappingNode) and isinstance(part, str):
            entry = next(
                (
                    (k, v)
                    for k, v in pairs(node)
                    if isinstance(k, ScalarNode) and scalar(k) == part
                ),
                None,
            )
            if entry is None:
                if i == len(loc) - 1 and not is_tag(node, part):
                    path = f"{path}.{part}" if path else part
                continue
            key, node = entry
            mark = key.start_mark
            path = f"{path}.{part}" if path else part
        elif (
            isinstance(node, SequenceNode)
            and isinstance(part, int)
            and part < len(items(node))
        ):
            node = items(node)[part]
            mark = node.start_mark
            path = f"{path}[{part}]"
        else:
            break
    return line(mark), path


def is_tag(node: MappingNode, part: str) -> bool:
    return any(
        isinstance(k, ScalarNode)
        and scalar(k) in ("kind", "method")
        and isinstance(v, ScalarNode)
        and scalar(v) == part
        for k, v in pairs(node)
    )


def line(mark: Mark | None) -> int | None:
    return None if mark is None else mark.line + 1


def from_yaml(text: str, error: yaml.YAMLError) -> LineError:
    if isinstance(error, ReaderError):
        # Raised before parsing starts; the position counts characters.
        character, position = cast(tuple[int, int], (error.character, error.position))
        return LineError(
            text.count("\n", 0, position) + 1,
            "",
            "bad_character",
            f"The invisible character U+{character:04X} is not allowed; retype the line",
        )
    if isinstance(error, MarkedYAMLError):
        problem = error.problem or error.context or str(error)
        return LineError(
            line(error.problem_mark), "", "yaml_syntax", f"Not valid YAML: {problem}"
        )
    return LineError(None, "", "yaml_syntax", f"Not valid YAML: {error}")


# PyYAML's type stubs leave these untyped.


def events(text: str) -> Iterator[Event]:
    return yaml.parse(text, Loader=yaml.BaseLoader)


def construct(loader: yaml.BaseLoader, root: Node) -> object:
    return cast(object, loader.construct_document(root))  # pyright: ignore[reportUnknownMemberType]


def pairs(node: MappingNode) -> list[tuple[Node, Node]]:
    return cast(list[tuple[Node, Node]], node.value)


def items(node: SequenceNode) -> list[Node]:
    return cast(list[Node], node.value)


def scalar(node: ScalarNode) -> str:
    return cast(str, node.value)
