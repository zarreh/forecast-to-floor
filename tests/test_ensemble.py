import numpy as np
import pandas as pd
import pytest

from forecast_to_floor.forecast import ensemble


def _wide() -> pd.DataFrame:
    rng = np.random.default_rng(0)
    n = 300
    y = rng.uniform(900, 1100, n)
    return pd.DataFrame(
        {
            "origin": np.repeat(pd.to_datetime(["2023-01-01", "2023-02-01", "2023-03-01"]), 100),
            "split": "tuning",
            "warehouse": "W",
            "date": pd.date_range("2023-01-02", periods=n),
            "horizon": 1,
            "y": y,
            "good": y * rng.normal(1, 0.02, n),
            "bad": y * rng.normal(1.1, 0.10, n),
        }
    )


def test_optimized_weights_prefer_the_better_member() -> None:
    w = ensemble.fit_weights(_wide(), ["good", "bad"], "optimized")
    assert w.sum() == pytest.approx(1.0)
    assert w[0] > 0.9


def test_mean_and_inverse_weights() -> None:
    wide = _wide()
    assert ensemble.fit_weights(wide, ["good", "bad"], "mean").tolist() == [0.5, 0.5]
    inv = ensemble.fit_weights(wide, ["good", "bad"], "inverse_wmape")
    assert inv[0] > inv[1] and inv.sum() == pytest.approx(1.0)


def test_leave_one_origin_out_never_uses_the_held_out_origin() -> None:
    wide = _wide()
    pred, weights = ensemble.leave_one_origin_out(wide, ["good", "bad"], "optimized")
    assert len(pred) == len(wide) and len(weights) == 3
    first = wide["origin"] == wide["origin"].min()
    expected = ensemble.fit_weights(wide[~first], ["good", "bad"], "optimized")
    np.testing.assert_allclose(weights.iloc[0][["good", "bad"]].to_numpy(float), expected)


def test_family_mean_gives_each_family_equal_weight() -> None:
    wide = _wide().assign(good2=lambda d: d["good"])
    w = ensemble.fit_weights(
        wide, ["good", "good2", "bad"], "family_mean", families=["lgbm", "lgbm", "tft"]
    )
    assert w.tolist() == [0.25, 0.25, 0.5]
    with pytest.raises(ValueError, match="family"):
        ensemble.fit_weights(wide, ["good", "bad"], "family_mean")
