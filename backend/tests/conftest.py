import os
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import ROOT_DIR, get_settings
from app.core.db import get_db
from app.exams.images import StoredImage
from app.exams.loader import load_test
from app.exams.service import import_test
from app.main import app
from app.models import Base

TEST_BOT_TOKEN = "123456:test-token"
DEFAULT_TEST_DATABASE_URL = "postgresql+psycopg://app:app@localhost:5432/app_test"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def pinned_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("BOT_TOKEN", TEST_BOT_TOKEN)
    monkeypatch.setenv("WEBHOOK_SECRET", "test-secret")
    monkeypatch.setenv("PUBLIC_URL", "https://app.example")
    monkeypatch.setenv("DEV_FAKE_USER", "false")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def database_url() -> str:
    return os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL)


@pytest.fixture
async def engine(database_url: str) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(database_url)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
    except OperationalError:
        pytest.exit(
            "Test database not reachable. Start it: docker compose up -d --wait db"
        )
    yield engine
    await engine.dispose()


@pytest.fixture
async def db(engine: AsyncEngine) -> AsyncIterator[AsyncSession]:
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
async def client(engine: AsyncEngine) -> AsyncIterator[AsyncClient]:
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def get_test_db() -> AsyncIterator[AsyncSession]:
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = get_test_db
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
async def test_id(db: AsyncSession) -> int:
    loaded = load_test(ROOT_DIR / "content" / "example" / "geography" / "sample.yaml")
    stored = {
        path: StoredImage(hash=f"hash-{i}", width=800, height=600)
        for i, path in enumerate(sorted(loaded.images))
    }
    now = datetime(2026, 11, 1, tzinfo=UTC)
    return (await import_test(db, loaded, stored, now=now)).test_id
