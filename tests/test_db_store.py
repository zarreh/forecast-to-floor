import pandas as pd
import pytest
from sqlalchemy import text

from forecast_to_floor.db.engine import get_engine
from forecast_to_floor.forecast import metrics
from forecast_to_floor.forecast.store import load_predictions, save_backtest

pytestmark = pytest.mark.db


def test_save_replaces_previous_result_and_loads_back() -> None:
    engine = get_engine()
    pred = pd.DataFrame(
        {
            "origin": pd.Timestamp("2023-01-01"),
            "split": "tuning",
            "warehouse": "Prague_1",
            "date": pd.date_range("2023-01-02", periods=3),
            "horizon": [1, 2, 3],
            "y": [100.0, 100.0, 100.0],
            "yhat": [90.0, 100.0, 110.0],
        }
    )
    kwargs = dict(
        round_name="pytest",
        setup="dummy",
        model_type="lightgbm",
        split="tuning",
        spec={"type": "lightgbm"},
        summary=metrics.summarize(pred),
        predictions=pred,
        breakdowns={"warehouse": metrics.breakdown(pred, "warehouse")},
        importance=pd.Series({"dow": 1.0}),
        duration_s=1.0,
    )
    try:
        save_backtest(engine, run_id="pytest-1", **kwargs)
        save_backtest(engine, run_id="pytest-2", **kwargs)
        with engine.connect() as conn:
            runs = (
                conn.execute(
                    text("SELECT run_id FROM forecast.backtest_run WHERE round = 'pytest'")
                )
                .scalars()
                .all()
            )
        assert runs == ["pytest-2"]
        loaded = load_predictions(engine, ["dummy"], "tuning", round_name="pytest")
        assert loaded["yhat"].tolist() == [90.0, 100.0, 110.0]
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM forecast.backtest_run WHERE round = 'pytest'"))
