from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BACKEND_DIR.parent

TIMEZONE = ZoneInfo("Asia/Tashkent")


def to_sqlalchemy_url(url: str) -> str:
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url.removeprefix(prefix)
    return url


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_DIR / ".env", extra="ignore")

    database_url: str = "postgresql://app:app@localhost:5432/app"
    bot_token: SecretStr = SecretStr("")
    webhook_secret: SecretStr = SecretStr("")
    public_url: str = "http://localhost:5173"
    media_dir: Path = ROOT_DIR / "media"
    dev_fake_user: bool = False
    sentry_dsn: SecretStr | None = None

    @field_validator("media_dir")
    @classmethod
    def from_root(cls, path: Path) -> Path:
        return path if path.is_absolute() else ROOT_DIR / path

    @property
    def sqlalchemy_url(self) -> str:
        return to_sqlalchemy_url(self.database_url)


@lru_cache
def get_settings() -> Settings:
    return Settings()
