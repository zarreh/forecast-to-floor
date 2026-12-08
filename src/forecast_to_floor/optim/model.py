"""Two-stage staffing model (Pyomo + HiGHS).

Stage 1 (here and now): the roster, i.e. integer workers ``y[w, p, s]`` on each 5-day weekly
pattern ``p`` and shift ``s``. It is fixed for the whole planning horizon.

Stage 2 (per demand scenario ξ, day d, shift s): overtime ``o``, temp-agency hours ``t`` and
unmet hours ``u`` that close the gap between rostered hours and required hours.

    min  Σ wage·H·present[w,d,s]  +  Σ_ξ π_ξ Σ wage·(c_ot·o + c_tmp·t + c_un·u)
    s.t. H·present + o + t + u ≥ req[ξ,w,d,s]
         o ≤ max_ot · present
         t ≤ temp_cap[w,s]                    Σ_{w∈pool} t ≤ pool_cap[pool,s]
         present ≥ min_staff  (open days)     Σ_{p,s} y ≤ max_headcount[w]

with ``present[w,d,s] = Σ_p works[p, weekday(d)] · y[w,p,s]``. A single scenario gives the
deterministic plan; many scenarios give the stochastic plan. With the roster fixed the model is an
LP that prices a plan against any demand (out-of-sample evaluation).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
import pyomo.environ as pyo
from pyomo.contrib.solver.common.factory import SolverFactory as ContribSolverFactory

from forecast_to_floor.optim.params import DAYS, OpsParams


@dataclass
class PlanResult:
    """A solved plan: roster, daily recourse, expected costs and solver status."""

    roster: pd.DataFrame  # warehouse, pattern, shift, workers
    daily: (
        pd.DataFrame
    )  # scenario, warehouse, date, shift, required, rostered, overtime, temp, unmet
    costs: dict[str, float]  # expected cost components (EUR)
    status: str
    solve_seconds: float
    details: dict[str, Any] = field(default_factory=dict)


def _groups(params: OpsParams, warehouses: list[str]) -> list[list[str]]:
    """Independent sub-problems: each temp pool together, every other warehouse alone."""
    pooled = params.pools[params.pools["warehouse"].isin(warehouses)]
    groups = [list(g["warehouse"]) for _, g in pooled.groupby("pool")]
    seen = set(pooled["warehouse"])
    return groups + [[w] for w in warehouses if w not in seen]


def solve_plan(
    required: pd.DataFrame,
    params: OpsParams,
    fixed_roster: pd.DataFrame | None = None,
    time_limit: float = 120.0,
    mip_gap: float = 0.005,
) -> PlanResult:
    """Plan (or, with ``fixed_roster``, evaluate) staffing for ``required`` hours.

    ``required`` has ``warehouse, date, shift, required_hours`` and optionally ``scenario``.
    """
    req = required.copy()
    if "scenario" not in req:
        req["scenario"] = 0
    warehouses = sorted(req["warehouse"].unique())
    parts = [
        _solve_group(req[req["warehouse"].isin(g)], params, g, fixed_roster, time_limit, mip_gap)
        for g in _groups(params, warehouses)
    ]
    costs: dict[str, float] = {}
    for p in parts:
        for k, v in p.costs.items():
            costs[k] = costs.get(k, 0.0) + v
    statuses = {p.status for p in parts}
    return PlanResult(
        roster=pd.concat([p.roster for p in parts], ignore_index=True),
        daily=pd.concat([p.daily for p in parts], ignore_index=True),
        costs=costs,
        status="optimal" if statuses == {"optimal"} else ",".join(sorted(statuses)),
        solve_seconds=sum(p.solve_seconds for p in parts),
        details={"groups": [p.details for p in parts]},
    )


def _solve_group(
    req: pd.DataFrame,
    params: OpsParams,
    warehouses: list[str],
    fixed_roster: pd.DataFrame | None,
    time_limit: float,
    mip_gap: float,
) -> PlanResult:
    c = params.costs
    H = c["shift_hours"]
    wh = params.warehouses.set_index("warehouse").loc[warehouses].to_dict(orient="index")
    shifts = list(params.shifts["shift"])
    pattern_table = params.patterns.set_index("pattern")
    pattern_names = list(pattern_table.index)
    works = {(p, day): int(pattern_table.loc[p, day]) for p in pattern_names for day in DAYS}
    scenarios = sorted(req["scenario"].unique())
    prob = 1.0 / len(scenarios)
    dates = pd.date_range(req["date"].min(), req["date"].max())
    D = list(range(len(dates)))
    weekday = {d: DAYS[dates[d].day_of_week] for d in D}

    full = pd.MultiIndex.from_product(
        [scenarios, warehouses, D, shifts], names=["scenario", "w", "d", "s"]
    ).to_frame(index=False)
    req = req.assign(d=(req["date"] - dates[0]).dt.days, w=req["warehouse"], s=req["shift"])
    full = full.merge(req[["scenario", "w", "d", "s", "required_hours"]], how="left")
    full["required_hours"] = full["required_hours"].fillna(0.0)
    need = full.set_index(["scenario", "w", "d", "s"])["required_hours"].to_dict()
    open_day = (full.groupby(["w", "d"])["required_hours"].max() > 0).to_dict()

    m = pyo.ConcreteModel()
    m.W, m.P, m.S, m.D = (pyo.Set(initialize=x) for x in (warehouses, pattern_names, shifts, D))
    m.X = pyo.Set(initialize=scenarios)
    m.y = pyo.Var(m.W, m.P, m.S, domain=pyo.NonNegativeIntegers)
    m.o = pyo.Var(m.X, m.W, m.D, m.S, domain=pyo.NonNegativeReals)
    m.t = pyo.Var(m.X, m.W, m.D, m.S, domain=pyo.NonNegativeReals)
    m.u = pyo.Var(m.X, m.W, m.D, m.S, domain=pyo.NonNegativeReals)

    def present(m: Any, w: str, d: int, s: str) -> Any:
        return sum(works[(p, weekday[d])] * m.y[w, p, s] for p in m.P)

    m.present = pyo.Expression(m.W, m.D, m.S, rule=present)
    m.cover = pyo.Constraint(
        m.X,
        m.W,
        m.D,
        m.S,
        rule=lambda m, x, w, d, s: (
            H * m.present[w, d, s] + m.o[x, w, d, s] + m.t[x, w, d, s] + m.u[x, w, d, s]
            >= need[(x, w, d, s)]
        ),
    )
    m.overtime = pyo.Constraint(
        m.X,
        m.W,
        m.D,
        m.S,
        rule=lambda m, x, w, d, s: m.o[x, w, d, s] <= c["max_overtime_hours"] * m.present[w, d, s],
    )
    m.temp_cap = pyo.Constraint(
        m.X,
        m.W,
        m.D,
        m.S,
        rule=lambda m, x, w, d, s: m.t[x, w, d, s] <= float(wh[w][f"temp_cap_{s}"]),
    )
    m.headcount = pyo.Constraint(
        m.W,
        rule=lambda m, w: (
            sum(m.y[w, p, s] for p in m.P for s in m.S) <= int(wh[w]["max_headcount"])
        ),
    )
    m.min_staff = pyo.Constraint(
        m.W,
        m.D,
        m.S,
        rule=lambda m, w, d, s: (
            m.present[w, d, s] >= int(wh[w]["min_staff_per_shift"])
            if open_day.get((w, d), False)
            else pyo.Constraint.Skip
        ),
    )
    pools = params.pools[params.pools["warehouse"].isin(warehouses)]
    if len(pools):
        caps = params.pool_caps.set_index(["pool", "shift"])["temp_cap_hours"]
        members = pools.groupby("pool")["warehouse"].apply(list).to_dict()
        m.pool_cap = pyo.Constraint(
            list(members),
            m.X,
            m.D,
            m.S,
            rule=lambda m, pool, x, d, s: (
                sum(m.t[x, w, d, s] for w in members[pool]) <= float(caps[(pool, s)])
            ),
        )

    wage = {w: float(wh[w]["hourly_wage"]) for w in warehouses}
    m.cost_roster = pyo.Expression(
        expr=sum(wage[w] * H * m.present[w, d, s] for w in m.W for d in m.D for s in m.S)
    )
    m.cost_overtime = pyo.Expression(
        expr=prob
        * sum(
            wage[w] * c["overtime_premium"] * m.o[x, w, d, s]
            for x in m.X
            for w in m.W
            for d in m.D
            for s in m.S
        )
    )
    m.cost_temp = pyo.Expression(
        expr=prob
        * sum(
            wage[w] * c["temp_premium"] * m.t[x, w, d, s]
            for x in m.X
            for w in m.W
            for d in m.D
            for s in m.S
        )
    )
    m.cost_unmet = pyo.Expression(
        expr=prob
        * sum(
            wage[w] * c["unmet_penalty"] * m.u[x, w, d, s]
            for x in m.X
            for w in m.W
            for d in m.D
            for s in m.S
        )
    )
    m.obj = pyo.Objective(expr=m.cost_roster + m.cost_overtime + m.cost_temp + m.cost_unmet)

    if fixed_roster is not None:
        fixed = fixed_roster.set_index(["warehouse", "pattern", "shift"])["workers"]
        for w in warehouses:
            for p in pattern_names:
                for s in shifts:
                    m.y[w, p, s].fix(int(fixed.get((w, p, s), 0)))

    start = time.time()
    res = ContribSolverFactory("highs").solve(
        m,
        time_limit=time_limit,
        rel_gap=mip_gap,
        load_solutions=False,
        raise_exception_on_nonoptimal_result=False,
    )
    elapsed = time.time() - start
    solution = res.solution_status.name  # optimal, feasible, infeasible, noSolution
    if solution not in ("optimal", "feasible"):
        raise RuntimeError(
            f"Staffing model for {warehouses} found no feasible solution "
            f"({res.termination_condition})"
        )
    res.solution_loader.load_vars()
    status = solution

    roster = pd.DataFrame(
        [
            {
                "warehouse": w,
                "pattern": p,
                "shift": s,
                "workers": round(pyo.value(m.y[w, p, s])),
            }
            for w in warehouses
            for p in pattern_names
            for s in shifts
        ]
    )
    roster = roster[roster["workers"] > 0].reset_index(drop=True)
    idx = list(m.o.keys())
    daily = pd.DataFrame(idx, columns=["scenario", "warehouse", "d", "shift"])
    daily["date"] = dates[daily["d"].to_numpy()]
    daily["required"] = [need[k] for k in idx]
    daily["rostered"] = [H * pyo.value(m.present[k[1], k[2], k[3]]) for k in idx]
    daily["overtime"] = [pyo.value(m.o[k]) for k in idx]
    daily["temp"] = [pyo.value(m.t[k]) for k in idx]
    daily["unmet"] = [pyo.value(m.u[k]) for k in idx]
    daily[["overtime", "temp", "unmet"]] = (
        daily[["overtime", "temp", "unmet"]].clip(lower=0).round(4)
    )
    costs = {
        "roster": float(pyo.value(m.cost_roster)),
        "overtime": float(pyo.value(m.cost_overtime)),
        "temp": float(pyo.value(m.cost_temp)),
        "unmet": float(pyo.value(m.cost_unmet)),
    }
    costs["total"] = float(np.sum(list(costs.values())))
    return PlanResult(
        roster=roster,
        daily=daily.drop(columns="d"),
        costs=costs,
        status=status,
        solve_seconds=elapsed,
        details={
            "warehouses": warehouses,
            "n_scenarios": len(scenarios),
            "termination": res.termination_condition.name,
            "objective": res.incumbent_objective,
            "bound": res.objective_bound,
        },
    )
