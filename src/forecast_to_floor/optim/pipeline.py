"""Staffing studies: deterministic vs stochastic plans for one forecast, evaluated out of sample.

For a forecast made at ``origin`` the study:

1. solves the **deterministic** plan on the point forecast;
2. solves the **stochastic** (two-stage) plan on ``n_scenarios`` demand scenarios drawn from the
   backtest error model;
3. prices both rosters, with recourse re-optimised, against ``n_eval`` fresh scenarios
   (``oos``) and, when known, against the **actual** orders (``actual``).

The difference in expected out-of-sample cost is the value of the stochastic solution (VSS).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import pandas as pd
from sqlalchemy import Engine

from forecast_to_floor.forecast.uncertainty import ErrorModel
from forecast_to_floor.optim.model import PlanResult, solve_plan
from forecast_to_floor.optim.params import OpsParams, required_hours
from forecast_to_floor.optim.store import save_evaluation, save_plan, summarize_evaluation

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class StudyResult:
    """Plans and their out-of-sample evaluations for one study."""

    plans: dict[str, PlanResult]
    evaluations: pd.DataFrame  # kind, demand_set, warehouse, KPIs


def _orders(frame: pd.DataFrame, column: str) -> pd.DataFrame:
    cols = (
        ["scenario", "warehouse", "date", column]
        if "scenario" in frame
        else ["warehouse", "date", column]
    )
    return frame[cols].rename(columns={column: "orders"})


def run_study(
    *,
    study: str,
    origin: pd.Timestamp,
    forecast: pd.DataFrame,
    error_model: ErrorModel,
    params: OpsParams,
    actual: pd.DataFrame | None = None,
    n_scenarios: int = 30,
    n_eval: int = 200,
    seed: int = 0,
    engine: Engine | None = None,
    time_limit: float = 300.0,
) -> StudyResult:
    """``forecast`` has warehouse, date, horizon, yhat; ``actual`` has warehouse, date, orders."""
    settings: dict[str, Any] = {
        "n_scenarios": n_scenarios,
        "n_eval": n_eval,
        "seed": seed,
        "costs": params.costs,
    }
    point_req = required_hours(_orders(forecast, "yhat"), params)
    scen = error_model.sample(forecast, n_scenarios, seed=seed)
    log.info("%s: solving deterministic plan", study)
    plans = {"deterministic": solve_plan(point_req, params, time_limit=time_limit)}
    log.info("%s: solving stochastic plan (%d scenarios)", study, n_scenarios)
    plans["stochastic"] = solve_plan(
        required_hours(_orders(scen, "orders"), params), params, time_limit=time_limit
    )

    demand_sets = {
        "oos": required_hours(
            _orders(error_model.sample(forecast, n_eval, seed=seed + 10_000), "orders"), params
        )
    }
    if actual is not None:
        demand_sets["actual"] = required_hours(actual[["warehouse", "date", "orders"]], params)

    rows = []
    for kind, plan in plans.items():
        plan_id = f"{study}:{kind}"
        if engine is not None:
            save_plan(
                engine,
                plan_id=plan_id,
                study=study,
                kind=kind,
                origin=origin,
                plan=plan,
                settings=settings,
            )
        for name, req in demand_sets.items():
            log.info("%s: evaluating %s plan on %s", study, kind, name)
            ev = solve_plan(req, params, fixed_roster=plan.roster, time_limit=time_limit)
            kpis = summarize_evaluation(ev, params)
            if engine is not None:
                save_evaluation(engine, plan_id, name, kpis)
            rows.append(kpis.assign(kind=kind, demand_set=name))
    return StudyResult(plans=plans, evaluations=pd.concat(rows, ignore_index=True))


def vss_table(evaluations: pd.DataFrame) -> pd.DataFrame:
    """Deterministic vs stochastic cost per demand set (all warehouses)."""
    allwh = evaluations[evaluations["warehouse"] == "ALL"]
    out = allwh.pivot_table(index="demand_set", columns="kind", values="total_cost")
    out["vss"] = out["deterministic"] - out["stochastic"]
    out["vss_pct"] = out["vss"] / out["deterministic"]
    return out
