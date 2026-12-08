"""Bounded what-if analysis: re-plan staffing under changed assumptions.

Used by the agent tool and the dashboard. Every override has a validated range, the model is the
deterministic plan (fast: ~1 s per warehouse group), and results are compared with the baseline
plan built from the same forecast and default parameters.
"""

from __future__ import annotations

import dataclasses
from typing import Any

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, field_validator

from forecast_to_floor.optim.model import PlanResult, solve_plan
from forecast_to_floor.optim.params import OpsParams, required_hours


class WhatIfRequest(BaseModel):
    """Bounded what-if overrides; unknown or out-of-range values are rejected.

    Attributes:
        warehouses: Warehouses to re-plan.
        demand_multiplier: Scales forecast orders (0.7-1.5).
        minutes_per_order_multiplier: Productivity change, below 1 is faster (0.7-1.3).
        wage_multiplier: Scales wages (0.8-1.5).
        overtime_premium: Overtime as a multiple of the wage (1-2.5).
        temp_premium: Temp hours as a multiple of the wage (1-3).
        max_overtime_hours: Overtime per worker per shift (0-4).
        temp_capacity_multiplier: Scales temp capacity (0-3).
        unmet_penalty: Unmet hours as a multiple of the wage (1-10).
    """

    model_config = ConfigDict(extra="forbid")

    warehouses: list[str] = Field(min_length=1, max_length=7)
    demand_multiplier: float = Field(1.0, ge=0.7, le=1.5, description="Scale forecast orders")
    minutes_per_order_multiplier: float = Field(
        1.0, ge=0.7, le=1.3, description="Productivity change (<1 = faster picking)"
    )
    wage_multiplier: float = Field(1.0, ge=0.8, le=1.5)
    overtime_premium: float | None = Field(None, ge=1.0, le=2.5)
    temp_premium: float | None = Field(None, ge=1.0, le=3.0)
    max_overtime_hours: float | None = Field(None, ge=0.0, le=4.0)
    temp_capacity_multiplier: float = Field(1.0, ge=0.0, le=3.0)
    unmet_penalty: float | None = Field(None, ge=1.0, le=10.0)

    @field_validator("warehouses")
    @classmethod
    def _unique(cls, v: list[str]) -> list[str]:
        return sorted(set(v))


def apply_overrides(params: OpsParams, req: WhatIfRequest) -> OpsParams:
    """Return a copy of ``params`` with the request's overrides applied."""
    wh = params.warehouses.copy()
    wh["minutes_per_order"] *= req.minutes_per_order_multiplier
    wh["hourly_wage"] *= req.wage_multiplier
    for col in [c for c in wh.columns if c.startswith("temp_cap_")]:
        wh[col] *= req.temp_capacity_multiplier
    caps = params.pool_caps.assign(
        temp_cap_hours=params.pool_caps["temp_cap_hours"] * req.temp_capacity_multiplier
    )
    costs = dict(params.costs)
    for key in ("overtime_premium", "temp_premium", "max_overtime_hours", "unmet_penalty"):
        value = getattr(req, key)
        if value is not None:
            costs[key] = float(value)
    return dataclasses.replace(params, warehouses=wh, pool_caps=caps, costs=costs)


def _summary(plan: PlanResult, req_hours: pd.DataFrame) -> dict[str, Any]:
    d = plan.daily
    by_wh = plan.roster.groupby("warehouse")["workers"].sum().astype(int).to_dict()
    by_shift = plan.roster.groupby("shift")["workers"].sum().astype(int).to_dict()
    hours = d[["required", "rostered", "overtime", "temp", "unmet"]].sum()
    return {
        "costs_eur": {k: round(v) for k, v in plan.costs.items()},
        "headcount": int(plan.roster["workers"].sum()),
        "headcount_by_warehouse": by_wh,
        "headcount_by_shift": by_shift,
        "hours": {k: round(float(v)) for k, v in hours.items()},
        "idle_hours": round(float((d["rostered"] - d["required"]).clip(lower=0).sum())),
        "required_hours": round(float(req_hours["required_hours"].sum())),
        "status": plan.status,
    }


def run_what_if(forecast: pd.DataFrame, params: OpsParams, req: WhatIfRequest) -> dict[str, Any]:
    """``forecast`` has warehouse, date, yhat (the final test-period forecast)."""
    unknown = set(req.warehouses) - set(params.warehouses["warehouse"])
    if unknown:
        raise ValueError(f"Unknown warehouses: {sorted(unknown)}")
    fc = forecast[forecast["warehouse"].isin(req.warehouses)]
    base_orders = fc.rename(columns={"yhat": "orders"})[["warehouse", "date", "orders"]]
    base_req = required_hours(base_orders, params)
    baseline = solve_plan(base_req, params, time_limit=30)

    scen_params = apply_overrides(params, req)
    scen_orders = base_orders.assign(orders=base_orders["orders"] * req.demand_multiplier)
    scen_req = required_hours(scen_orders, scen_params)
    scenario = solve_plan(scen_req, scen_params, time_limit=30)

    base_s, scen_s = _summary(baseline, base_req), _summary(scenario, scen_req)
    total_b, total_s = base_s["costs_eur"]["total"], scen_s["costs_eur"]["total"]
    return {
        "request": req.model_dump(exclude_none=True),
        "period": [str(fc["date"].min().date()), str(fc["date"].max().date())],
        "baseline": base_s,
        "scenario": scen_s,
        "delta": {
            "total_cost_eur": total_s - total_b,
            "total_cost_pct": round((total_s - total_b) / total_b, 4) if total_b else None,
            "headcount": scen_s["headcount"] - base_s["headcount"],
            "cost_per_order_baseline": round(total_b / float(base_orders["orders"].sum()), 3),
            "cost_per_order_scenario": round(total_s / float(scen_orders["orders"].sum()), 3),
        },
    }
