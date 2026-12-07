import numpy as np
import pandas as pd
import pytest

from forecast_to_floor.optim.model import solve_plan
from forecast_to_floor.optim.params import generate, required_hours, roster_patterns


def _orders(warehouses: list[str], level: float = 1000.0, days: int = 14) -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=days)
    return pd.concat(
        [pd.DataFrame({"warehouse": w, "date": dates, "orders": level}) for w in warehouses]
    )


def test_roster_patterns_work_five_days() -> None:
    patterns = roster_patterns(5)
    assert len(patterns) == 21
    assert (patterns.drop(columns="pattern").sum(axis=1) == 5).all()


def test_required_hours_split_by_shift() -> None:
    params = generate(_orders(["Brno_1"]))
    req = required_hours(_orders(["Brno_1"]).head(1), params)
    wh = params.wh("Brno_1")
    total = 1000 * wh["minutes_per_order"] / 60 / params.costs["utilisation"]
    assert req["required_hours"].sum() == pytest.approx(total)
    assert set(req["shift"]) == {"early", "late", "night"}


def test_plan_covers_demand_and_recourse_order_is_overtime_then_temps() -> None:
    orders = _orders(["Brno_1"])
    params = generate(orders)
    req = required_hours(orders, params)
    plan = solve_plan(req, params)
    assert plan.status == "optimal"
    daily = plan.daily
    covered = daily["rostered"] + daily["overtime"] + daily["temp"] + daily["unmet"]
    assert (covered >= daily["required"] - 1e-3).all()  # solver feasibility tolerance
    assert daily["unmet"].sum() == pytest.approx(0.0, abs=1e-6)

    # A demand surge priced against the fixed roster: overtime first, then temps.
    surge = req.assign(required_hours=req["required_hours"] * 1.3)
    ev = solve_plan(surge, params, fixed_roster=plan.roster)
    assert ev.costs["roster"] == pytest.approx(plan.costs["roster"])
    assert ev.costs["overtime"] > 0
    assert ev.daily["overtime"].sum() >= ev.daily["temp"].sum()


def test_shared_temp_pool_is_respected() -> None:
    whs = ["Prague_1", "Prague_2", "Prague_3"]
    orders = _orders(whs, days=7)
    params = generate(orders)
    req = required_hours(orders, params)
    plan = solve_plan(req, params)
    surge = req.assign(required_hours=req["required_hours"] * 1.6)
    ev = solve_plan(surge, params, fixed_roster=plan.roster)
    caps = params.pool_caps.set_index("shift")["temp_cap_hours"]
    used = ev.daily.groupby(["date", "shift"])["temp"].sum()
    for (_, shift), hours in used.items():
        assert hours <= caps[shift] + 1e-6


def test_stochastic_plan_uses_all_scenarios() -> None:
    orders = _orders(["Frankfurt_1"], level=1800.0, days=7)
    params = generate(orders)
    scen = pd.concat(
        [
            orders.assign(scenario=i, orders=orders["orders"] * f)
            for i, f in enumerate([0.9, 1.0, 1.2])
        ]
    )
    plan = solve_plan(required_hours(scen, params), params)
    assert plan.daily["scenario"].nunique() == 3
    assert plan.details["groups"][0]["n_scenarios"] == 3


def test_study_compares_plans_out_of_sample() -> None:
    from forecast_to_floor.forecast.uncertainty import ErrorModel
    from forecast_to_floor.optim.pipeline import run_study, vss_table

    rng = np.random.default_rng(0)
    dates = pd.date_range("2024-01-01", periods=14)
    backtest = pd.DataFrame(
        {
            "origin": np.repeat(pd.to_datetime(["2023-01-01", "2023-06-01", "2023-09-01"]), 14),
            "warehouse": "Frankfurt_1",
            "horizon": np.tile(np.arange(1, 15), 3),
            "yhat": 1800.0,
            "y": 1800.0 * np.exp(rng.normal(0, 0.08, 42)),
        }
    )
    forecast = pd.DataFrame(
        {"warehouse": "Frankfurt_1", "date": dates, "horizon": np.arange(1, 15), "yhat": 1800.0}
    )
    params = generate(forecast.rename(columns={"yhat": "orders"}))
    actual = forecast.rename(columns={"yhat": "orders"}).assign(orders=1900.0)
    res = run_study(
        study="t",
        origin=pd.Timestamp("2023-12-31"),
        forecast=forecast,
        error_model=ErrorModel.fit(backtest),
        params=params,
        actual=actual,
        n_scenarios=5,
        n_eval=10,
    )
    ev = res.evaluations
    assert set(ev["demand_set"]) == {"oos", "actual"}
    allwh = ev[ev["warehouse"] == "ALL"]
    assert (allwh["service_level"] <= 1.0).all() and (allwh["total_cost_p90"] >= 0).all()
    table = vss_table(ev)
    assert {"deterministic", "stochastic", "vss"} <= set(table.columns)


def test_what_if_is_bounded_and_reports_deltas() -> None:
    from pydantic import ValidationError

    from forecast_to_floor.optim.whatif import WhatIfRequest, run_what_if

    with pytest.raises(ValidationError):
        WhatIfRequest(warehouses=["Brno_1"], demand_multiplier=3.0)
    forecast = _orders(["Brno_1"], days=7).rename(columns={"orders": "yhat"})
    params = generate(forecast.rename(columns={"yhat": "orders"}))
    out = run_what_if(
        forecast,
        params,
        WhatIfRequest(warehouses=["Brno_1"], demand_multiplier=1.2, max_overtime_hours=0.0),
    )
    assert out["delta"]["total_cost_eur"] > 0
    assert out["scenario"]["hours"]["overtime"] == 0
    assert out["scenario"]["required_hours"] == pytest.approx(
        1.2 * out["baseline"]["required_hours"], rel=0.01
    )
