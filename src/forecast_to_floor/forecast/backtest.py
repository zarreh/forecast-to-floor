"""Rolling-origin backtesting.

For every origin (cutoff date) the runner:

1. builds the targets: observed open days in the following ``horizon_days``, for warehouses with
   at least ``min_history_days`` of history at the cutoff;
2. hands the model a :class:`ForecastContext` holding history cut at the origin and a calendar
   with train-only columns masked;
3. validates the output and attaches actuals and breakdown columns.

Origins are split into *tuning* (used for all development decisions) and *confirm* (scored only
to confirm the final choice). The Kaggle test period is never part of a backtest.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

import numpy as np
import pandas as pd
import yaml
from joblib import Parallel, delayed

from forecast_to_floor.forecast.metrics import add_breakdown_columns
from forecast_to_floor.forecast.panel import KEYS, ForecastContext, Panel
from forecast_to_floor.settings import PROJECT_ROOT

Split = Literal["tuning", "confirm", "all"]
DEFAULT_CONFIG = PROJECT_ROOT / "configs" / "backtest.yaml"


class Forecaster(Protocol):
    """A model that produces a forecast for ``ctx.targets`` from ``ctx`` alone."""

    name: str

    def fit_predict(self, ctx: ForecastContext) -> pd.DataFrame:
        """Return ``warehouse, date, yhat`` for exactly the rows in ``ctx.targets``."""
        ...


ForecasterFactory = Callable[[], Forecaster]


@dataclass(frozen=True)
class BacktestConfig:
    """Backtest design: window length, minimum history and the origin lists.

    Attributes:
        horizon_days: Forecast window in days (61, like the Kaggle test period).
        min_history_days: History a warehouse needs before it is scored.
        tuning_origins: Origins used for every development decision.
        confirm_origins: Held-back origins, scored only to confirm the choice.
    """

    horizon_days: int
    min_history_days: int
    tuning_origins: tuple[pd.Timestamp, ...]
    confirm_origins: tuple[pd.Timestamp, ...]

    @classmethod
    def from_yaml(cls, path: Path = DEFAULT_CONFIG) -> BacktestConfig:
        """Read the ``backtest`` block of ``configs/backtest.yaml``."""
        raw = yaml.safe_load(path.read_text())["backtest"]
        return cls(
            horizon_days=int(raw["horizon_days"]),
            min_history_days=int(raw["min_history_days"]),
            tuning_origins=_dates(raw["tuning_origins"]),
            confirm_origins=_dates(raw["confirm_origins"]),
        )

    def origins(self, split: Split = "tuning") -> list[tuple[pd.Timestamp, str]]:
        """Origins with their split label.

        Args:
            split: ``"tuning"``, ``"confirm"`` or ``"all"`` (sorted by date).
        """
        tuning = [(o, "tuning") for o in self.tuning_origins]
        confirm = [(o, "confirm") for o in self.confirm_origins]
        if split == "tuning":
            return tuning
        if split == "confirm":
            return confirm
        return sorted(tuning + confirm)


def build_targets(
    panel: Panel, cutoff: pd.Timestamp, horizon_days: int, min_history_days: int
) -> pd.DataFrame:
    """Observed rows in ``(cutoff, cutoff + horizon]`` for warehouses with enough history."""
    end = cutoff + pd.Timedelta(days=horizon_days)
    orders = panel.orders
    first_seen = orders.groupby("warehouse")["date"].min()
    eligible = first_seen[(cutoff - first_seen).dt.days >= min_history_days].index
    in_window = (orders["date"] > cutoff) & (orders["date"] <= end)
    targets = orders.loc[in_window & orders["warehouse"].isin(eligible), [*KEYS, "orders"]]
    return targets.rename(columns={"orders": "y"}).reset_index(drop=True)


def _validate(pred: pd.DataFrame, targets: pd.DataFrame, model_name: str) -> pd.DataFrame:
    missing_cols = {*KEYS, "yhat"} - set(pred.columns)
    if missing_cols:
        raise ValueError(f"{model_name}: prediction is missing columns {sorted(missing_cols)}")
    pred = pred[[*KEYS, "yhat"]]
    if pred.duplicated(KEYS).any():
        raise ValueError(f"{model_name}: duplicate prediction rows")
    merged = targets.merge(pred, on=KEYS, how="left", indicator=True)
    if (merged["_merge"] != "both").any() or len(pred) != len(targets):
        raise ValueError(f"{model_name}: predictions do not match the requested targets")
    if not np.isfinite(merged["yhat"].to_numpy(dtype=float)).all():
        raise ValueError(f"{model_name}: non-finite predictions")
    return merged.drop(columns="_merge")


@dataclass(frozen=True)
class BacktestResult:
    predictions: pd.DataFrame  # origin, split, warehouse, date, y, yhat, horizon + breakdowns
    importance: pd.DataFrame | None  # origin, feature, importance (models that expose it)


def run_origin(
    factory: ForecasterFactory,
    panel: Panel,
    cutoff: pd.Timestamp,
    split: str,
    cfg: BacktestConfig,
) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    """Forecast one origin with a fresh model.

    Args:
        factory: Zero-argument callable returning a new forecaster.
        panel: All data; the model only ever sees a leakage-safe context.
        cutoff: The origin (last observed day).
        split: ``"tuning"`` or ``"confirm"``.
        cfg: Backtest design.

    Returns:
        The validated predictions (``origin, split, warehouse, date, y, yhat, horizon``)
        and the model's feature importance, or ``None`` if it has none.
    """
    targets = build_targets(panel, cutoff, cfg.horizon_days, cfg.min_history_days)
    model = factory()
    ctx = panel.context(cutoff, targets[KEYS])
    pred = _validate(model.fit_predict(ctx), targets, model.name)
    pred.insert(0, "split", split)
    pred.insert(0, "origin", cutoff)
    pred["horizon"] = (pred["date"] - cutoff).dt.days
    importance = None
    if hasattr(model, "feature_importance"):
        imp = model.feature_importance()
        importance = pd.DataFrame(
            {"origin": cutoff, "feature": imp.index, "importance": imp.to_numpy()}
        )
    return pred, importance


def run_backtest_detailed(
    factory: ForecasterFactory,
    panel: Panel,
    cfg: BacktestConfig,
    split: Split = "tuning",
    origins: Sequence[tuple[pd.Timestamp, str]] | None = None,
    n_jobs: int = 1,
) -> BacktestResult:
    """Run ``factory`` over the origins of ``split``; keep predictions and importances."""
    todo = list(origins) if origins is not None else cfg.origins(split)
    if n_jobs == 1:
        parts = [run_origin(factory, panel, o, s, cfg) for o, s in todo]
    else:
        parts = Parallel(n_jobs=n_jobs)(
            delayed(run_origin)(factory, panel, o, s, cfg) for o, s in todo
        )
    pred = pd.concat([p for p, _ in parts], ignore_index=True)
    importances = [i for _, i in parts if i is not None]
    return BacktestResult(
        predictions=add_breakdown_columns(pred, panel.calendar),
        importance=pd.concat(importances, ignore_index=True) if importances else None,
    )


def run_backtest(
    factory: ForecasterFactory,
    panel: Panel,
    cfg: BacktestConfig,
    split: Split = "tuning",
    origins: Sequence[tuple[pd.Timestamp, str]] | None = None,
    n_jobs: int = 1,
) -> pd.DataFrame:
    """Run ``factory`` over the origins of ``split`` and return scored-ready predictions."""
    return run_backtest_detailed(factory, panel, cfg, split, origins, n_jobs).predictions


def forecast_future(
    factory: ForecasterFactory, panel: Panel, targets: pd.DataFrame
) -> pd.DataFrame:
    """Forecast rows after the last observed date (the Kaggle test period)."""
    return fit_future(factory, panel, targets)[1]


def fit_future(
    factory: ForecasterFactory, panel: Panel, targets: pd.DataFrame
) -> tuple[Forecaster, pd.DataFrame]:
    """Like :func:`forecast_future`, also returning the fitted model (to explain it)."""
    cutoff = panel.orders["date"].max()
    model = factory()
    ctx = panel.context(cutoff, targets[KEYS])
    pred = model.fit_predict(ctx)
    checked = _validate(pred, targets[KEYS].assign(y=np.nan), model.name).drop(columns="y")
    checked["horizon"] = (checked["date"] - cutoff).dt.days
    return model, checked


def _dates(values: Sequence[str | dt.date]) -> tuple[pd.Timestamp, ...]:
    return tuple(pd.Timestamp(v) for v in values)
