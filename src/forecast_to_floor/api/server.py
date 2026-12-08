"""App factory: ``uvicorn forecast_to_floor.api.server:app``."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from forecast_to_floor.api import routes_agent, routes_data
from forecast_to_floor.api.ratelimit import RateLimiter
from forecast_to_floor.db.engine import get_engine
from forecast_to_floor.settings import PROJECT_ROOT, get_settings

# Uvicorn configures this logger, so startup notes show in the server log at INFO.
log = logging.getLogger("uvicorn.error")


def _psycopg_url(sqlalchemy_url: str) -> str:
    return sqlalchemy_url.replace("postgresql+psycopg://", "postgresql://", 1)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    from langchain_core.tracers.langchain import wait_for_all_tracers
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
    from psycopg_pool import AsyncConnectionPool

    from forecast_to_floor.agent.graph import build_agent
    from forecast_to_floor.agent.threads import prune_forever
    from forecast_to_floor.agent.tracing import tracing_enabled, tracing_project

    s = get_settings()
    app.state.engine = get_engine()
    with app.state.engine.begin() as conn:
        conn.exec_driver_sql("CREATE SCHEMA IF NOT EXISTS app")
    pool = AsyncConnectionPool(
        _psycopg_url(s.database_url),
        max_size=10,
        open=False,
        kwargs={"autocommit": True, "prepare_threshold": 0, "options": "-c search_path=app"},
    )
    await pool.open()
    saver = AsyncPostgresSaver(pool)  # type: ignore[arg-type]
    await saver.setup()
    app.state.graph = build_agent(app.state.engine, checkpointer=saver)
    if tracing_enabled():
        log.info("LangSmith tracing on (project %s)", tracing_project())
    else:
        log.info("LangSmith tracing off")
    pruning = None
    if s.thread_retention_days > 0:
        log.info("Conversations are deleted after %d idle day(s)", s.thread_retention_days)
        pruning = asyncio.create_task(prune_forever(saver, s.thread_retention_days, log=log))
    try:
        yield
    finally:
        if pruning:
            pruning.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await pruning
        wait_for_all_tracers()
        await pool.close()


def create_app(frontend_dir: Path | None = None, with_agent: bool = True) -> FastAPI:
    s = get_settings()
    app = FastAPI(
        title="Forecast-to-Floor",
        description="Orders forecast, staffing optimisation and an AI analyst.",
        lifespan=lifespan if with_agent else None,
    )
    app.state.running = set()
    app.state.agent_limiter = RateLimiter(
        s.agent_rate_per_minute, s.agent_rate_per_day, s.agent_daily_budget
    )
    app.state.whatif_limiter = RateLimiter(s.whatif_rate_per_minute, s.whatif_rate_per_day)
    if not with_agent:
        app.state.engine = get_engine()
    app.include_router(routes_data.router)
    if with_agent:
        app.include_router(routes_agent.router)

    dist = frontend_dir or (PROJECT_ROOT / "frontend" / "dist")
    if (dist / "index.html").exists():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str) -> FileResponse:
            if path.startswith("api/"):
                raise HTTPException(404)
            candidate = (dist / path).resolve()
            if path and candidate.is_file() and dist.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(dist / "index.html")

    return app


app = create_app()
