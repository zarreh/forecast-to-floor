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


def test_explanation_replaces_and_cascades_with_the_final_run() -> None:
    import numpy as np

    from forecast_to_floor.forecast.explain import Explanation, store_explanation

    engine = get_engine()
    dates = pd.to_datetime(["2024-04-01", "2024-04-02"])
    explanation = Explanation(
        rows=pd.DataFrame(
            {
                "warehouse": "Prague_1",
                "date": dates,
                "level": 100.0,
                "baseline": [1.0, 2.0],
                "trees_yhat": [95.0, 108.0],
                "blend": [1.0, -1.0],
                "yhat": [96.0, 107.0],
            }
        ),
        contributions=pd.DataFrame(
            {
                "warehouse": "Prague_1",
                "date": np.repeat(dates, 2),
                "feature": ["holiday", "warehouse"] * 2,
                "family": ["Holidays & closures", "Warehouse"] * 2,
                "value": ["yes", "Prague_1", "no", "Prague_1"],
                "contribution": [-8.0, 2.0, 3.0, 3.0],
            }
        ),
        tree_share=2 / 3,
        max_error=1e-7,
    )
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO forecast.final_run (run_name, setup, spec, cutoff, created_at) "
                    "VALUES ('pytest', 'pytest:dummy', '{}', '2024-03-15', now())"
                )
            )
        for _ in range(2):
            store_explanation(engine, "pytest", explanation, {"a:b": 1.0}, "TFT", refit=True)
        with engine.connect() as conn:
            total = conn.execute(
                text(
                    "SELECT sum(c.contribution) + sum(DISTINCT x.level + x.baseline + x.blend) "
                    "FROM forecast.final_explanation x JOIN forecast.final_contribution c "
                    "USING (run_name, warehouse, date) WHERE run_name = 'pytest' "
                    "AND date = '2024-04-01'"
                )
            ).scalar()
            n = conn.execute(
                text("SELECT count(*) FROM forecast.final_contribution WHERE run_name = 'pytest'")
            ).scalar()
        assert total == pytest.approx(96.0) and n == 4
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM forecast.final_run WHERE run_name = 'pytest'"))
    with engine.connect() as conn:
        left = conn.execute(
            text("SELECT count(*) FROM forecast.final_contribution WHERE run_name = 'pytest'")
        ).scalar()
    assert left == 0
