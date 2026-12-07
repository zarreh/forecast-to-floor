"""Runtime settings, read from environment variables (``F2F_`` prefix)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings. Every field can be overridden by an ``F2F_``-prefixed env var."""

    model_config = SettingsConfigDict(env_prefix="F2F_", extra="ignore")

    data_dir: Path = PROJECT_ROOT / "data"
    database_url: str = "postgresql+psycopg://f2f:f2f@localhost:55433/f2f"
    mlflow_tracking_uri: str = "http://localhost:5050"
    optuna_storage_url: str = "postgresql+psycopg://f2f:f2f@localhost:55433/optuna"
    kaggle_competition: str = "rohlik-orders-forecasting-challenge"

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"


@lru_cache
def get_settings() -> Settings:
    return Settings()
