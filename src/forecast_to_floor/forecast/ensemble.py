"""Forecast combinations of backtested setups.

Members are referenced as ``round:setup`` and read from ``forecast.backtest_prediction``.

Scoring is honest: on the tuning split, weights for each origin are fitted on the *other*
tuning origins (leave-one-origin-out). Weights for the confirm split (and the final forecast) are
fitted on all tuning origins and then applied unchanged.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from sqlalchemy import Engine, text

WeightMethod = Literal["mean", "inverse_wmape", "optimized"]
KEY_COLUMNS = ["origin", "split", "warehouse", "date", "horizon", "y"]


def load_members(engine: Engine, members: Sequence[str], split: str) -> pd.DataFrame:
    """Wide frame: key columns plus one prediction column per member (``round:setup``)."""
    frames = []
    for member in members:
        round_name, setup = member.split(":", 1)
        sql = text(
            "SELECT p.origin, p.split, p.warehouse, p.date, p.horizon, p.y, p.yhat "
            "FROM forecast.backtest_prediction p JOIN forecast.backtest_run r USING (run_id) "
            "WHERE r.round = :round AND r.setup = :setup AND r.split = :split"
        )
        df = pd.read_sql(
            sql,
            engine,
            params={"round": round_name, "setup": setup, "split": split},
            parse_dates=["origin", "date"],
        )
        if df.empty:
            raise ValueError(f"No {split} predictions stored for {member}")
        frames.append(df.set_index(KEY_COLUMNS)["yhat"].rename(member))
    wide = pd.concat(frames, axis=1, join="inner").reset_index()
    return wide


def _wmape(y: np.ndarray, yhat: np.ndarray) -> float:
    return float(np.abs(yhat - y).sum() / y.sum())


def fit_weights(wide: pd.DataFrame, members: Sequence[str], method: WeightMethod) -> np.ndarray:
    """Member weights for a method.

    Args:
        wide: Frame from :func:`load_members` with the actuals ``y``.
        members: ``round:setup`` labels.
        method: ``mean``, ``inverse_wmape`` or ``optimized`` (SLSQP on the simplex).

    Returns:
        Non-negative weights that sum to 1.
    """
    preds = wide[list(members)].to_numpy()
    y = wide["y"].to_numpy()
    k = len(members)
    if method == "mean":
        return np.full(k, 1.0 / k, dtype=float)
    if method == "inverse_wmape":
        inv = np.array([1.0 / _wmape(y, preds[:, i]) for i in range(k)], dtype=float)
        return np.asarray(inv / inv.sum(), dtype=float)

    def loss(w: np.ndarray) -> float:
        return _wmape(y, preds @ w)

    result = minimize(
        loss,
        np.full(k, 1.0 / k),
        method="SLSQP",
        bounds=[(0.0, 1.0)] * k,
        constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1.0}],
    )
    w = np.clip(result.x, 0.0, None)
    return np.asarray(w / w.sum(), dtype=float)


def combine(wide: pd.DataFrame, members: Sequence[str], weights: np.ndarray) -> pd.DataFrame:
    """Weighted average of the member columns, keeping the key columns."""
    out = wide[KEY_COLUMNS].copy()
    out["yhat"] = wide[list(members)].to_numpy() @ weights
    return out


def leave_one_origin_out(
    wide: pd.DataFrame, members: Sequence[str], method: WeightMethod
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Out-of-origin ensemble predictions and the weights used for each origin."""
    parts, weight_rows = [], []
    for origin in sorted(wide["origin"].unique()):
        held = wide["origin"] == origin
        w = fit_weights(wide[~held], members, method)
        parts.append(combine(wide[held], members, w))
        weight_rows.append({"origin": origin, **dict(zip(members, w, strict=True))})
    return pd.concat(parts, ignore_index=True), pd.DataFrame(weight_rows)


def run_ensemble(
    engine: Engine,
    calendar: pd.DataFrame,
    name: str,
    members: Sequence[str],
    method: WeightMethod,
    round_name: str = "r4_ensembles",
    use_mlflow: bool = True,
) -> dict[str, dict[str, float]]:
    """Score an ensemble on tuning (leave-one-origin-out) and, if available, on confirm.

    Returns the headline summary per split. The final weights (fitted on all tuning origins)
    are stored in the run spec, so the final forecast can reuse them.
    """
    from forecast_to_floor.forecast.experiments import record_result
    from forecast_to_floor.forecast.metrics import add_breakdown_columns

    tuning = load_members(engine, members, "tuning")
    loo_pred, loo_weights = leave_one_origin_out(tuning, members, method)
    final_w = fit_weights(tuning, members, method)
    spec = {
        "type": "ensemble",
        "members": list(members),
        "method": method,
        "weights": dict(zip(members, final_w.round(6).tolist(), strict=True)),
    }
    out = {}
    tuning_spec = {
        **spec,
        "loo_weights": {
            str(pd.Timestamp(r["origin"]).date()): {m: round(float(r[m]), 6) for m in members}
            for _, r in loo_weights.iterrows()
        },
    }
    res = record_result(
        round_name=round_name,
        description=f"{method} ensemble of {', '.join(members)}",
        label=name,
        model_type="ensemble",
        split="tuning",
        spec=tuning_spec,
        pred=add_breakdown_columns(loo_pred, calendar),
        importance=None,
        duration=0.0,
        engine=engine,
        use_mlflow=use_mlflow,
    )
    out["tuning"] = res.summary
    try:
        confirm = load_members(engine, members, "confirm")
    except ValueError:
        return out
    res = record_result(
        round_name=round_name,
        description=f"{method} ensemble of {', '.join(members)} (tuning weights)",
        label=name,
        model_type="ensemble",
        split="confirm",
        spec=spec,
        pred=add_breakdown_columns(combine(confirm, members, final_w), calendar),
        importance=None,
        duration=0.0,
        engine=engine,
        use_mlflow=use_mlflow,
    )
    out["confirm"] = res.summary
    return out
