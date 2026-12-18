import argparse
import asyncio
import json
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.attempts.models import Attempt
from app.auth.models import User
from app.auth.service import find_user
from app.core.base import utcnow
from app.core.config import get_settings
from app.core.db import SessionLocal, engine
from app.events.models import Event
from app.exams import images
from app.exams.errors import ContentError
from app.exams.loader import LoadedTest, load_test
from app.exams.schemas import CHANNEL
from app.exams.service import ImportResult, import_test
from app.grades.service import calibrate
from app.grades.service import render as render_calibration
from app.reports.service import build, render
from app.telegram import bot, channels


class Args(argparse.Namespace):
    command: str = ""
    file: Path = Path()
    first: date = date.min
    last: date = date.min
    telegram_id: str = ""
    channel: str = ""
    purge: bool = False


def parse(argv: Sequence[str] | None) -> Args:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("openapi", help="print the API's OpenAPI schema as JSON")
    check = commands.add_parser("check", help="validate a test file without a database")
    check.add_argument("file", type=Path)
    import_ = commands.add_parser(
        "import", help="add a test file, or update it by slug"
    )
    import_.add_argument("file", type=Path)
    report = commands.add_parser(
        "report", help="print usage numbers for a period of local days"
    )
    report.add_argument("--from", dest="first", type=date.fromisoformat, required=True)
    report.add_argument("--to", dest="last", type=date.fromisoformat, required=True)
    commands.add_parser(
        "calibrate",
        help="rebuild every test's percentiles and grades from its first attempts",
    )
    commands.add_parser(
        "set-webhook", help="point the bot's webhook at PUBLIC_URL with WEBHOOK_SECRET"
    )
    commands.add_parser(
        "set-menu-button", help="make the bot's menu button open the app at PUBLIC_URL"
    )
    channel = commands.add_parser(
        "channel", help="check that the bot can see who joined a channel"
    )
    channel.add_argument("channel", help="the channel's username, like @examples")
    delete_ = commands.add_parser(
        "delete-user",
        help="delete a user, their identities, sessions and open attempts",
    )
    delete_.add_argument("telegram_id")
    delete_.add_argument(
        "--purge",
        action="store_true",
        help="also delete their submitted attempts and events, as for a test account",
    )
    return parser.parse_args(argv, namespace=Args())


def main(argv: Sequence[str] | None = None) -> int:
    args = parse(argv)

    match args.command:
        case "openapi":
            # Imported here so commands that don't need the web app don't load it.
            from app.main import app

            json.dump(app.openapi(), sys.stdout)

        case "check":
            loaded = load(args.file)
            if loaded is None:
                return 1
            questions, count = loaded.test.question_count, len(loaded.images)
            print(f"{args.file}: {questions} questions, {count} images, no errors")

        case "import":
            loaded = load(args.file)
            if loaded is None:
                return 1
            # Images go first: they are named by content, so a failed import leaves only
            # files that the next run reuses.
            media_dir = get_settings().media_dir
            stored: dict[str, images.StoredImage] = {}
            new = 0
            for written, path in loaded.images.items():
                image = images.convert(path)
                new += images.save(media_dir, image)
                stored[written] = image.stored
            result = asyncio.run(import_into_db(loaded, stored))
            test = loaded.test
            action = "added" if result.created else "updated"
            print(
                f"{action} {test.exam}/{test.subject}/{test.slug}: {result.questions} questions, "
                f"{len(stored)} images ({new} new)"
            )

        case "report":
            if args.last < args.first:
                print("--to is before --from", file=sys.stderr)
                return 1
            print(asyncio.run(report_from_db(args.first, args.last)))

        case "calibrate":
            print(asyncio.run(calibrate_from_db()))

        case "set-webhook":
            settings = get_settings()
            secret = settings.webhook_secret.get_secret_value()
            if not secret:
                print("WEBHOOK_SECRET is not set", file=sys.stderr)
                return 1
            url = bot.app_url() + "telegram/webhook"
            params = {
                "url": url,
                "secret_token": secret,
                "allowed_updates": ["message"],
                "drop_pending_updates": True,
            }
            if not telegram("setWebhook", params):
                return 1
            print(f"webhook set to {url}")

        case "set-menu-button":
            button = {
                "type": "web_app",
                "text": bot.MENU_BUTTON_TEXT,
                "web_app": {"url": bot.app_url()},
            }
            if not telegram("setChatMenuButton", {"menu_button": button}):
                return 1
            print(f"menu button opens {bot.app_url()}")

        case "channel":
            if not CHANNEL.fullmatch(args.channel):
                print("write the channel's username, like @examples", file=sys.stderr)
                return 1
            try:
                found = asyncio.run(channels.bot_in(args.channel))
            except bot.BotApiError as e:
                print(
                    f"{e}\nCheck the username and that the bot is an admin of "
                    f"{args.channel}.",
                    file=sys.stderr,
                )
                return 1
            if found.status != "administrator":
                print(
                    f"{args.channel} ({found.title}): the bot is {found.status}, "
                    "not an admin, so the gate can't check members",
                    file=sys.stderr,
                )
                return 1
            print(f"{args.channel} ({found.title}): the bot is an admin, gates work")

        case "delete-user":
            deleted = asyncio.run(delete_user_from_db(args.telegram_id, args.purge))
            if deleted is None:
                print(f"no user with Telegram id {args.telegram_id}", file=sys.stderr)
                return 1
            print(
                f"deleted user {deleted.user_id} with {deleted.attempts} attempts "
                f"and {deleted.events} events"
            )

        case _:
            raise AssertionError(f"unhandled command {args.command!r}")

    return 0


def load(file: Path) -> LoadedTest | None:
    try:
        return load_test(file)
    except ContentError as e:
        print("\n".join(e.lines()), file=sys.stderr)
        return None


def telegram(method: str, params: dict[str, Any]) -> bool:
    try:
        asyncio.run(bot.call(method, params))
    except bot.BotApiError as e:
        print(e, file=sys.stderr)
        return False
    return True


async def import_into_db(
    loaded: LoadedTest, stored: dict[str, images.StoredImage]
) -> ImportResult:
    try:
        async with SessionLocal() as db:
            return await import_test(db, loaded, stored, now=utcnow())
    finally:
        await engine.dispose()


@dataclass(frozen=True)
class Deleted:
    user_id: int
    attempts: int
    events: int


async def delete_user(
    db: AsyncSession, telegram_id: str, *, purge: bool
) -> Deleted | None:
    user = await find_user(db, "telegram", telegram_id)
    if user is None:
        return None
    attempts = delete(Attempt).where(Attempt.user_id == user.id)
    if not purge:
        attempts = attempts.where(Attempt.submitted_at.is_(None))
    removed = (await db.scalars(attempts.returning(Attempt.id))).all()
    events: Sequence[int] = []
    if purge:
        mine = delete(Event).where(Event.user_id == user.id)
        events = (await db.scalars(mine.returning(Event.id))).all()
    await db.execute(delete(User).where(User.id == user.id))
    await db.commit()
    return Deleted(user.id, len(removed), len(events))


async def delete_user_from_db(telegram_id: str, purge: bool) -> Deleted | None:
    try:
        async with SessionLocal() as db:
            return await delete_user(db, telegram_id, purge=purge)
    finally:
        await engine.dispose()


async def calibrate_from_db() -> str:
    try:
        async with SessionLocal() as db:
            return render_calibration(await calibrate(db))
    finally:
        await engine.dispose()


async def report_from_db(first: date, last: date) -> str:
    try:
        async with SessionLocal() as db:
            return render(await build(db, first, last))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    sys.exit(main())
