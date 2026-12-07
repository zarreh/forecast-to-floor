"""Database engine helpers."""

from __future__ import annotations

from functools import lru_cache

from sqlalchemy import Engine, create_engine

from forecast_to_floor.settings import get_settings

SCHEMAS = ("raw", "core", "forecast", "optim", "app")


@lru_cache
def get_engine(url: str | None = None) -> Engine:
    return create_engine(url or get_settings().database_url, pool_pre_ping=True)
