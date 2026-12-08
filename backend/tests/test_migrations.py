"""
Alembic runs here against the test database, from an empty schema. The other tests build
tables with create_all, so they can't notice a migration missing something autogenerate
doesn't detect, like a CHECK constraint.
"""

from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import CheckConstraint, Engine, create_engine, inspect, text

from app.core.config import BACKEND_DIR, get_settings
from app.models import Base


def alembic_config() -> Config:
    config = Config()  # without alembic.ini, env.py leaves pytest's logging alone
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    return config


@pytest.fixture
def empty_db(database_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    monkeypatch.setenv(
        "DATABASE_URL", database_url
    )  # env.py migrates the settings' URL
    get_settings.cache_clear()
    engine = create_engine(database_url)
    reset_schema(engine)
    yield engine
    reset_schema(engine)
    engine.dispose()


def reset_schema(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))


def test_migrations_create_every_check_and_partial_index(empty_db: Engine) -> None:
    command.upgrade(alembic_config(), "head")
    inspector = inspect(empty_db)

    expected: dict[str, set[str]] = {}
    actual: dict[str, set[str]] = {}
    for table in Base.metadata.sorted_tables:
        expected[table.name] = {
            str(c.name) for c in table.constraints if isinstance(c, CheckConstraint)
        } | {
            str(i.name)
            for i in table.indexes
            if i.dialect_options["postgresql"]["where"] is not None
        }
        actual[table.name] = {
            str(c["name"]) for c in inspector.get_check_constraints(table.name)
        } | {
            str(i["name"])
            for i in inspector.get_indexes(table.name)
            if i.get("dialect_options", {}).get("postgresql_where")
        }

    assert actual == expected
