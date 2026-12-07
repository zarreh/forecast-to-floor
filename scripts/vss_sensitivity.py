"""How much does planning for uncertainty pay as operational flexibility shrinks?

Re-runs the test-period staffing study (deterministic vs stochastic, evaluated on fresh scenarios)
under tighter overtime and temp-agency limits and prints a Markdown table for the docs.

    uv run python scripts/vss_sensitivity.py
"""

from __future__ import annotations

import pandas as pd

from forecast_to_floor import repository as repo
from forecast_to_floor.db.engine import get_engine
from forecast_to_floor.forecast.final import backtest_predictions
from forecast_to_floor.forecast.uncertainty import ErrorModel
from forecast_to_floor.optim.pipeline import run_study, vss_table
from forecast_to_floor.optim.store import load_params
from forecast_to_floor.optim.whatif import WhatIfRequest, apply_overrides

HALF_POOL = {"temp_capacity_multiplier": 0.5}
SETTINGS = [
    ("Base case (2 h overtime, full temp pool)", {}),
    ("1 h overtime per shift", {"max_overtime_hours": 1.0}),
    ("1 h overtime, half the temp pool", {"max_overtime_hours": 1.0, **HALF_POOL}),
    ("No overtime, half the temp pool", {"max_overtime_hours": 0.0, **HALF_POOL}),
]


def main() -> None:
    engine = get_engine()
    final = repo.final_run(engine)
    assert final is not None, "Produce the final forecast first"
    forecast = repo.final_forecast(engine)[["warehouse", "date", "horizon", "yhat"]]
    forecast["date"] = pd.to_datetime(forecast["date"])
    error_model = ErrorModel.fit(backtest_predictions(engine, final["setup"]))
    base = load_params(engine)
    warehouses = sorted(forecast["warehouse"].unique())
    rows = []
    for label, overrides in SETTINGS:
        params = apply_overrides(base, WhatIfRequest(warehouses=warehouses, **overrides))
        result = run_study(
            study="sensitivity",
            origin=pd.Timestamp(str(final["cutoff"])),
            forecast=forecast,
            error_model=error_model,
            params=params,
            n_scenarios=30,
            n_eval=100,
        )
        t = vss_table(result.evaluations).loc["oos"]
        heads = {k: int(p.roster["workers"].sum()) for k, p in result.plans.items()}
        rows.append(
            f"| {label} | {heads['deterministic']:,} → {heads['stochastic']:,} | "
            f"€{t['deterministic'] / 1e6:.2f}M | €{t['stochastic'] / 1e6:.2f}M | "
            f"€{t['vss'] / 1e3:,.0f}k ({t['vss_pct'] * 100:.1f}%) |"
        )
        print(rows[-1], flush=True)
    print("\n| Flexibility | Headcount (det → stoch) | Det. cost | Stoch. cost | VSS |")
    print("| --- | --- | ---: | ---: | ---: |")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
