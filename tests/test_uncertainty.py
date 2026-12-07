import numpy as np
import pandas as pd
import pytest

from forecast_to_floor.forecast.uncertainty import ErrorModel, coverage, intervals


def _backtest(seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for origin in pd.date_range("2023-01-01", periods=6, freq="MS"):
        common = rng.normal(0, 0.05)
        for w in ["A", "B"]:
            level = common + rng.normal(0, 0.03)
            for h in range(1, 29):
                yhat = 1000.0
                y = yhat * np.exp(level + rng.normal(0, 0.04))
                rows.append((origin, w, origin + pd.Timedelta(days=h), h, y, yhat))
    return pd.DataFrame(rows, columns=["origin", "warehouse", "date", "horizon", "y", "yhat"])


def test_error_model_recovers_noise_scales() -> None:
    em = ErrorModel.fit(_backtest())
    assert em.common_sd == pytest.approx(0.05, abs=0.04)
    assert 0.02 < float(np.std(np.concatenate(list(em.noise.values())))) < 0.06


def test_scenarios_are_correlated_within_a_path_and_centred() -> None:
    bt = _backtest()
    em = ErrorModel.fit(bt)
    fc = bt[bt["origin"] == bt["origin"].max()][["warehouse", "date", "horizon", "yhat"]]
    sc = em.sample(fc, n=400, seed=3)
    assert sc["scenario"].nunique() == 400
    ratio = np.log(sc["orders"] / 1000.0)
    assert abs(ratio.mean()) < 0.02
    per_path = sc.assign(r=ratio).pivot_table(index="scenario", columns="warehouse", values="r")
    assert per_path.corr().loc["A", "B"] > 0.3  # shared market-level shock


def test_intervals_and_coverage() -> None:
    bt = _backtest()
    em = ErrorModel.fit(bt)
    test = bt[bt["origin"] == bt["origin"].max()]
    bands = intervals(em.sample(test, n=300, seed=1))
    assert {"p10", "p50", "p90"} <= set(bands.columns)
    assert (bands["p10"] <= bands["p50"]).all() and (bands["p50"] <= bands["p90"]).all()
    assert 0.5 < coverage(test, bands) <= 1.0
