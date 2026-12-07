import pandas as pd
import pytest

from forecast_to_floor.forecast import metrics


def test_wmape_bias_mape() -> None:
    y = pd.Series([100.0, 300.0])
    yhat = pd.Series([110.0, 270.0])
    assert metrics.wmape(y, yhat) == pytest.approx(40 / 400)
    assert metrics.bias(y, yhat) == pytest.approx(-20 / 400)
    assert metrics.mape(y, yhat) == pytest.approx((0.1 + 0.1) / 2)


def test_day_type_precedence() -> None:
    dates = pd.date_range("2024-04-29", periods=4)  # Mon..Thu
    cal = pd.DataFrame(
        {
            "warehouse": "W",
            "date": dates,
            "holiday": [False, False, True, False],
            "shops_closed": [False, False, False, False],
        }
    )
    pred = pd.DataFrame({"warehouse": "W", "date": dates, "horizon": [1, 7, 8, 15]})
    out = metrics.add_breakdown_columns(pred, cal)
    assert out["day_type"].tolist() == ["regular", "pre_holiday", "holiday", "post_holiday"]
    assert out["horizon_week"].tolist() == [1, 1, 2, 3]
    assert out["dow"].astype(str).tolist() == ["Mon", "Tue", "Wed", "Thu"]


def test_summarize_weights_origins_equally() -> None:
    pred = pd.DataFrame(
        {
            "origin": ["a"] * 3 + ["b"],
            "y": [100.0, 100.0, 100.0, 100.0],
            "yhat": [100.0, 100.0, 100.0, 50.0],
        }
    )
    s = metrics.summarize(pred)
    assert s["wmape_mean"] == pytest.approx(0.25)  # (0 + 0.5) / 2
    assert s["wmape_pooled"] == pytest.approx(50 / 400)
