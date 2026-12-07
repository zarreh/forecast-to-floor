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
