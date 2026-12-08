import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from app.exams.errors import ContentError
from app.exams.loader import load_test


class Args(argparse.Namespace):
    command: str = ""
    file: Path = Path()


def parse(argv: Sequence[str] | None) -> Args:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("openapi", help="print the API's OpenAPI schema as JSON")
    check = commands.add_parser("check", help="validate a test file without a database")
    check.add_argument("file", type=Path)
    return parser.parse_args(argv, namespace=Args())


def main(argv: Sequence[str] | None = None) -> int:
    args = parse(argv)

    match args.command:
        case "openapi":
            # Imported here so commands that don't need the web app don't load it.
            from app.main import app

            json.dump(app.openapi(), sys.stdout)

        case "check":
            try:
                loaded = load_test(args.file)
            except ContentError as e:
                print("\n".join(e.lines()), file=sys.stderr)
                return 1
            questions, images = loaded.test.question_count, len(loaded.images)
            print(f"{args.file}: {questions} questions, {images} images, no errors")

        case _:
            raise AssertionError(f"unhandled command {args.command!r}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
