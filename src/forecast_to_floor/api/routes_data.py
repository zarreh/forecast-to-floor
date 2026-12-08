"""Read-only JSON endpoints for the dashboard."""

from __future__ import annotations

import json
from typing import Annotated, Any, Literal

import pandas as pd
from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import Engine

from forecast_to_floor import repository as repo
from forecast_to_floor.api.ratelimit import client_ip
from forecast_to_floor.settings import get_settings

router = APIRouter(prefix="/api")
Split = Literal["tuning", "confirm"]


def _engine(request: Request) -> Engine:
    engine: Engine = request.app.state.engine
    return engine


def records(df: pd.DataFrame) -> list[dict[str, Any]]:
    data: list[dict[str, Any]] = json.loads(df.to_json(orient="records", date_format="iso"))
    for row in data:
        for k, v in row.items():
            if isinstance(v, str) and v.endswith("T00:00:00.000"):
                row[k] = v[:10]
    return data


@router.get("/health")
def health() -> dict[str, Any]:
    """Liveness, plus what the chat tells visitors about their conversations."""
    from forecast_to_floor.agent.tracing import tracing_enabled

    s = get_settings()
    return {
        "status": "ok",
        "agent": {"retention_days": s.thread_retention_days, "tracing": tracing_enabled()},
    }


@router.get("/overview")
def overview(request: Request) -> dict[str, Any]:
    """Headline numbers for the landing page."""
    e = _engine(request)
    run = repo.final_run(e)
    best = repo.leaderboard(e, "tuning", best_per_model_type=True)
    confirm = repo.leaderboard(e, "confirm", best_per_model_type=True)
    plans = repo.plans(e, "test_period")
    evals = repo.plan_evaluations(e, "test_period") if not plans.empty else pd.DataFrame()
    return {
        "final_run": json.loads(json.dumps(run, default=str)) if run else None,
        "best_by_family": records(best),
        "confirm_by_family": records(confirm),
        "plans": records(plans),
        "plan_evaluations": records(evals),
        "warehouses": records(repo.warehouses(e)),
    }


@router.get("/warehouses")
def warehouses(request: Request) -> list[dict[str, Any]]:
    return records(repo.warehouses(_engine(request)))


@router.get("/actuals")
def actuals(
    request: Request,
    warehouse: str | None = None,
    start: str | None = None,
    end: str | None = None,
) -> list[dict[str, Any]]:
    return records(repo.actuals(_engine(request), warehouse, start, end))


@router.get("/holidays")
def holidays(
    request: Request,
    warehouse: str | None = None,
    start: str | None = None,
    end: str | None = None,
) -> list[dict[str, Any]]:
    return records(repo.holidays(_engine(request), warehouse, start, end))


@router.get("/forecast")
def forecast(request: Request, warehouse: str | None = None) -> list[dict[str, Any]]:
    return records(repo.final_forecast(_engine(request), warehouse))


@router.get("/forecast/explain")
def forecast_explain(request: Request, warehouse: str, date: str | None = None) -> dict[str, Any]:
    """The SHAP waterfall of one forecast day (or the warehouse's whole test period)."""
    try:
        out = repo.forecast_explanation(_engine(request), warehouse, date)
    except repo.NoExplanationError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {**out, "drivers": records(out["drivers"])}


@router.get("/leaderboard")
def leaderboard(
    request: Request,
    split: Split = "tuning",
    best_per_model_type: bool = False,
    model_type: str | None = None,
    round_name: Annotated[str | None, Query(alias="round")] = None,
    limit: Annotated[int, Query(le=500)] = 100,
) -> list[dict[str, Any]]:
    df = repo.leaderboard(
        _engine(request), split, round_name, limit, model_type, best_per_model_type
    )
    return records(df)


@router.get("/origins")
def origins(request: Request) -> list[dict[str, Any]]:
    return records(repo.origins(_engine(request)))


@router.get("/compare")
def compare(
    request: Request,
    setups: Annotated[list[str], Query()],
    breakdown: Literal["warehouse", "horizon_week", "dow", "day_type", "origin", "month"],
    split: Split = "tuning",
) -> list[dict[str, Any]]:
    try:
        return records(repo.model_breakdown(_engine(request), setups[:8], breakdown, split))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/backtest-series")
def backtest_series(
    request: Request,
    setups: Annotated[list[str], Query()],
    origin: str,
    warehouse: str,
    split: Split = "tuning",
) -> list[dict[str, Any]]:
    return records(repo.backtest_series(_engine(request), setups[:6], origin, warehouse, split))


@router.get("/feature-importance")
def feature_importance(request: Request, setup: str, top: int = 25) -> list[dict[str, Any]]:
    return records(repo.feature_importance(_engine(request), setup, min(top, 60)))


@router.get("/staffing/plans")
def staffing_plans(request: Request, study: str | None = None) -> list[dict[str, Any]]:
    return records(repo.plans(_engine(request), study))


@router.get("/staffing/evaluations")
def staffing_evaluations(
    request: Request, study: str = "test_period", warehouse: str | None = None
) -> list[dict[str, Any]]:
    return records(repo.plan_evaluations(_engine(request), study, warehouse))


@router.get("/staffing/roster")
def staffing_roster(request: Request, plan_id: str) -> list[dict[str, Any]]:
    return records(repo.plan_roster(_engine(request), plan_id))


@router.get("/staffing/daily")
def staffing_daily(
    request: Request, plan_id: str, warehouse: str | None = None
) -> list[dict[str, Any]]:
    return records(repo.plan_daily(_engine(request), plan_id, warehouse))


@router.post("/staffing/what-if")
def staffing_what_if(request: Request, body: dict[str, Any]) -> dict[str, Any]:
    from pydantic import ValidationError

    from forecast_to_floor.optim.store import load_params
    from forecast_to_floor.optim.whatif import WhatIfRequest, run_what_if

    request.app.state.whatif_limiter.check(client_ip(request))
    try:
        req = WhatIfRequest.model_validate(body)
    except ValidationError as exc:
        raise HTTPException(422, exc.errors(include_url=False)) from exc
    e = _engine(request)
    fc = repo.final_forecast(e)
    if fc.empty:
        raise HTTPException(409, "No final forecast yet")
    fc["date"] = pd.to_datetime(fc["date"])
    try:
        result = run_what_if(fc, load_params(e), req)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    out: dict[str, Any] = json.loads(json.dumps(result, default=str))
    return out
