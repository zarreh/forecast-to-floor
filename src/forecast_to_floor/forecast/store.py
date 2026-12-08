"""Persist backtest results to Postgres (``forecast`` schema) and read them back."""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from typing import Any

import pandas as pd
from sqlalchemy import Engine, bindparam, text
from sqlalchemy.dialects.postgresql import JSONB

BREAKDOWNS = ("origin", "warehouse", "horizon_week", "dow", "day_type", "month", "next_off")
PREDICTION_COLUMNS = ["origin", "split", "warehouse", "date", "horizon", "y", "yhat"]


def save_backtest(
    engine: Engine,
    *,
    run_id: str,
    round_name: str,
    setup: str,
    model_type: str,
    split: str,
    spec: dict[str, Any],
    summary: dict[str, float],
    predictions: pd.DataFrame,
    breakdowns: dict[str, pd.DataFrame],
    importance: pd.Series | None,
    duration_s: float,
) -> None:
    """Replace any previous result for (round, setup, split) with this one."""
    run_row = pd.DataFrame(
        [
            {
                "run_id": run_id,
                "round": round_name,
                "setup": setup,
                "model_type": model_type,
                "split": split,
                "spec": spec,
                "wmape_mean": summary["wmape_mean"],
                "wmape_std": summary["wmape_std"],
                "wmape_worst": summary["wmape_worst"],
                "wmape_pooled": summary["wmape_pooled"],
                "bias_mean": summary["bias_mean"],
                "mape_mean": summary["mape_mean"],
                "n_origins": int(summary["n_origins"]),
                "duration_s": duration_s,
                "created_at": dt.datetime.now(dt.UTC),
            }
        ]
    )
    preds = predictions[PREDICTION_COLUMNS].assign(run_id=run_id)
    preds["origin"] = pd.to_datetime(preds["origin"]).dt.date
    preds["date"] = pd.to_datetime(preds["date"]).dt.date
    metric_rows = pd.concat(
        [
            frame.rename(columns={name: "key"})
            .assign(breakdown=name, key=lambda f: f["key"].astype(str))
            .loc[:, ["breakdown", "key", "wmape", "bias", "mape", "n"]]
            for name, frame in breakdowns.items()
        ],
        ignore_index=True,
    ).assign(run_id=run_id)

    with engine.begin() as conn:
        conn.execute(
            text(
                "DELETE FROM forecast.backtest_run "
                "WHERE round = :round AND setup = :setup AND split = :split"
            ),
            {"round": round_name, "setup": setup, "split": split},
        )
        run_row.to_sql(
            "backtest_run",
            conn,
            schema="forecast",
            if_exists="append",
            index=False,
            dtype={"spec": JSONB},
        )
        preds.to_sql(
            "backtest_prediction",
            conn,
            schema="forecast",
            if_exists="append",
            index=False,
            chunksize=10_000,
        )
        metric_rows.to_sql(
            "backtest_metric", conn, schema="forecast", if_exists="append", index=False
        )
        if importance is not None:
            imp = importance.rename("importance").rename_axis("feature").reset_index()
            imp.assign(run_id=run_id).to_sql(
                "feature_importance", conn, schema="forecast", if_exists="append", index=False
            )


def load_runs(engine: Engine, round_name: str | None = None) -> pd.DataFrame:
    sql = "SELECT * FROM forecast.backtest_run"
    params: dict[str, Any] = {}
    if round_name:
        sql += " WHERE round = :round"
        params["round"] = round_name
    return pd.read_sql(text(sql + " ORDER BY wmape_mean"), engine, params=params)


def load_predictions(
    engine: Engine, setups: Sequence[str], split: str, round_name: str | None = None
) -> pd.DataFrame:
    """Predictions of several setups in long format (one ``setup`` column)."""
    sql = (
        "SELECT r.setup, r.round, p.origin, p.split, p.warehouse, p.date, p.horizon, p.y, p.yhat "
        "FROM forecast.backtest_prediction p JOIN forecast.backtest_run r USING (run_id) "
        "WHERE r.setup IN :setups AND r.split = :split"
    )
    params: dict[str, Any] = {"setups": list(setups), "split": split}
    if round_name:
        sql += " AND r.round = :round"
        params["round"] = round_name
    stmt = text(sql).bindparams(bindparam("setups", expanding=True))
    out = pd.read_sql(stmt, engine, params=params, parse_dates=["origin", "date"])
    return out
