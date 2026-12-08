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

    # AI analyst
    llm_provider: str = "openai"  # any init_chat_model provider, e.g. openai, ollama, anthropic
    llm_model: str = "gpt-4.1-mini"
    ollama_base_url: str = "http://localhost:11434"
    ollama_num_ctx: int = 16384
    agent_max_model_calls: int = 10
    agent_max_tool_calls: int = 12
    agent_max_question_chars: int = 1000
    # Conversations: deleted after this many days without activity (0 keeps them forever); the
    # session cookie that unlocks them lives as long. Secure cookies need HTTPS (production).
    thread_retention_days: int = 1
    cookie_secure: bool = False

    # Public demo protection
    trust_proxy_headers: bool = False
    agent_rate_per_minute: int = 6
    agent_rate_per_day: int = 60
    agent_daily_budget: int = 800
    whatif_rate_per_minute: int = 20
    whatif_rate_per_day: int = 300

    @property
    def raw_dir(self) -> Path:
        """Folder of the raw competition CSVs."""
        return self.data_dir / "raw"


@lru_cache
def get_settings() -> Settings:
    """Cached :class:`Settings` instance."""
    return Settings()
