"""Persist optimisation parameters, plans and evaluations (``optim`` schema)."""

from __future__ import annotations

import datetime as dt
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import Engine, text
from sqlalchemy.dialects.postgresql import JSONB

from forecast_to_floor.optim.model import PlanResult
from forecast_to_floor.optim.params import OpsParams


def save_params(engine: Engine, params: OpsParams, name: str = "default") -> None:
    content = {
        "shifts": params.shifts.to_dict(orient="records"),
        "patterns": params.patterns.to_dict(orient="records"),
        "pools": params.pools.to_dict(orient="records"),
        "pool_caps": params.pool_caps.to_dict(orient="records"),
        "costs": params.costs,
    }
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM optim.warehouse_params"))
        params.warehouses.to_sql(
            "warehouse_params", conn, schema="optim", if_exists="append", index=False
        )
        conn.execute(text("DELETE FROM optim.param_set WHERE name = :n"), {"n": name})
        pd.DataFrame([{"name": name, "content": content}]).to_sql(
            "param_set",
            conn,
            schema="optim",
            if_exists="append",
            index=False,
            dtype={"content": JSONB},
        )


def load_params(engine: Engine, name: str = "default") -> OpsParams:
    warehouses = pd.read_sql("SELECT * FROM optim.warehouse_params ORDER BY warehouse", engine)
    with engine.connect() as conn:
        content = conn.execute(
            text("SELECT content FROM optim.param_set WHERE name = :n"), {"n": name}
        ).scalar_one()
    return OpsParams(
        warehouses=warehouses,
        shifts=pd.DataFrame(content["shifts"]),
        patterns=pd.DataFrame(content["patterns"]),
        pools=pd.DataFrame(content["pools"], columns=["pool", "warehouse"]),
        pool_caps=pd.DataFrame(content["pool_caps"], columns=["pool", "shift", "temp_cap_hours"]),
        costs={k: float(v) for k, v in content["costs"].items()},
    )


def summarize_evaluation(result: PlanResult, params: OpsParams) -> pd.DataFrame:
    """Per-warehouse (and 'ALL') cost and service KPIs of an evaluated roster."""
    c = params.costs
    wage = params.warehouses.set_index("warehouse")["hourly_wage"]
    d = result.daily.copy()
    w = d["warehouse"].map(wage)
    d["roster_cost"] = w * d["rostered"]
    d["overtime_cost"] = w * c["overtime_premium"] * d["overtime"]
    d["temp_cost"] = w * c["temp_premium"] * d["temp"]
    d["unmet_cost"] = w * c["unmet_penalty"] * d["unmet"]
    d["idle"] = (d["rostered"] - d["required"]).clip(lower=0)
    cols = ["roster_cost", "overtime_cost", "temp_cost", "unmet_cost", "unmet", "idle", "required"]

    def kpis(frame: pd.DataFrame, label: str) -> dict[str, Any]:
        per_scen = frame.groupby("scenario")[cols].sum()
        total = per_scen[["roster_cost", "overtime_cost", "temp_cost", "unmet_cost"]].sum(axis=1)
        return {
            "warehouse": label,
            "n_scenarios": len(per_scen),
            **{k: float(per_scen[k].mean()) for k in cols[:4]},
            "total_cost": float(total.mean()),
            "total_cost_p90": float(np.quantile(total, 0.9)),
            "unmet_hours": float(per_scen["unmet"].mean()),
            "idle_hours": float(per_scen["idle"].mean()),
            "service_level": float(1 - per_scen["unmet"].sum() / per_scen["required"].sum()),
        }

    rows = [kpis(g, str(wh)) for wh, g in d.groupby("warehouse")]
    rows.append(kpis(d, "ALL"))
    return pd.DataFrame(rows)


def save_plan(
    engine: Engine,
    *,
    plan_id: str,
    study: str,
    kind: str,
    origin: pd.Timestamp,
    plan: PlanResult,
    settings: dict[str, Any],
) -> None:
    daily = (
        plan.daily.groupby(["warehouse", "date", "shift"])[
            ["required", "rostered", "overtime", "temp", "unmet"]
        ]
        .mean()
        .reset_index()
    )
    row = {
        "plan_id": plan_id,
        "study": study,
        "kind": kind,
        "origin": pd.Timestamp(origin).date(),
        "start_date": daily["date"].min().date(),
        "end_date": daily["date"].max().date(),
        "n_scenarios": int(plan.daily["scenario"].nunique()),
        "headcount": int(plan.roster["workers"].sum()),
        "expected_cost": plan.costs["total"],
        "costs": plan.costs,
        "status": plan.status,
        "solve_seconds": plan.solve_seconds,
        "settings": settings,
        "created_at": dt.datetime.now(dt.UTC),
    }
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM optim.plan WHERE plan_id = :p"), {"p": plan_id})
        pd.DataFrame([row]).to_sql(
            "plan",
            conn,
            schema="optim",
            if_exists="append",
            index=False,
            dtype={"costs": JSONB, "settings": JSONB},
        )
        plan.roster.assign(plan_id=plan_id).to_sql(
            "plan_roster", conn, schema="optim", if_exists="append", index=False
        )
        daily.assign(plan_id=plan_id, date=daily["date"].dt.date).to_sql(
            "plan_daily", conn, schema="optim", if_exists="append", index=False, chunksize=5000
        )


def save_evaluation(engine: Engine, plan_id: str, demand_set: str, kpis: pd.DataFrame) -> None:
    with engine.begin() as conn:
        conn.execute(
            text("DELETE FROM optim.plan_evaluation WHERE plan_id = :p AND demand_set = :d"),
            {"p": plan_id, "d": demand_set},
        )
        kpis.assign(plan_id=plan_id, demand_set=demand_set).to_sql(
            "plan_evaluation", conn, schema="optim", if_exists="append", index=False
        )
