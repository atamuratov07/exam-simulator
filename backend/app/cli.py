import argparse
import json
import sys


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("openapi", help="print the API's OpenAPI schema as JSON")
    args = parser.parse_args()

    if args.command == "openapi":
        # Imported here so commands that don't need the web app don't load it.
        from app.main import app

        json.dump(app.openapi(), sys.stdout)


if __name__ == "__main__":
    main()
