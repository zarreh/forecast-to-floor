"""LangSmith tracing for the analyst.

Off unless ``LANGSMITH_TRACING=true`` and ``LANGSMITH_API_KEY`` are set; LangChain reads those
(and ``LANGSMITH_PROJECT`` / ``LANGSMITH_ENDPOINT``) itself, so no code path changes when tracing
is on. Each run is named and tagged, and carries its thread and page as metadata, so LangSmith's
Threads view groups a conversation's turns.
"""

from __future__ import annotations

import os
from collections.abc import Iterable
from typing import Any

from forecast_to_floor.settings import get_settings

RUN_NAME = "floor_analyst"


def _env(*names: str) -> str:
    return next((os.environ[n] for n in names if os.environ.get(n)), "")


def tracing_enabled() -> bool:
    """Whether runs are sent to LangSmith: the flag is on and a key is set."""
    flag = _env("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2").strip().lower()
    return flag in {"true", "1", "yes"} and bool(_env("LANGSMITH_API_KEY", "LANGCHAIN_API_KEY"))


def tracing_project() -> str:
    return _env("LANGSMITH_PROJECT", "LANGCHAIN_PROJECT") or "default"


def run_config(
    thread_id: str, session: str | None = None, page: str | None = None, tags: Iterable[str] = ()
) -> dict[str, Any]:
    """Name, tags and metadata for one agent run (merged into its RunnableConfig)."""
    s = get_settings()
    metadata: dict[str, Any] = {"thread_id": thread_id}
    if session:
        metadata["session"] = session
    if page:
        metadata["page"] = page
    return {
        "run_name": RUN_NAME,
        "tags": ["floor-analyst", f"model:{s.llm_provider}/{s.llm_model}", *tags],
        "metadata": metadata,
    }
