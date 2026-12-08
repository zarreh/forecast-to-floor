"""Temporal Fusion Transformer (neuralforecast), one global model across warehouses.

* target: daily orders on a regular grid (closed days interpolated), robust-scaled per series;
* future-known inputs: holiday and closure flags, Christmas / Easter windows, day of week and
  annual Fourier terms;
* historical-only input: user activity (``user_activity_2``), seen only up to the cutoff.

The model is trained to forecast exactly ``h`` days ahead, so it needs one fit per origin.
"""

from __future__ import annotations

import logging
import os
from typing import Any

import numpy as np
import pandas as pd

from forecast_to_floor.forecast.models.common import (
    EXOG_COLUMNS,
    daily_series,
    known_ahead_exog,
    pick_targets,
)
from forecast_to_floor.forecast.panel import ForecastContext

TFT_DEFAULTS: dict[str, Any] = {
    "h": 61,
    "input_size": 182,
    "hidden_size": 64,
    "n_head": 4,
    "dropout": 0.1,
    "learning_rate": 1e-3,
    "max_steps": 800,
    "batch_size": 7,
    "windows_batch_size": 256,
    "scaler_type": "robust",
    "random_seed": 42,
    "use_user_activity": True,
    # Round 5: also feed the upcoming-day-off descriptors (off by default for reproducibility).
    "holiday_ahead": False,
}
FUTR_COLUMNS = [*EXOG_COLUMNS, "dow_sin", "dow_cos", "year_sin1", "year_cos1"]
AHEAD_GROUPS = ("christmas_eve", "easter", "new_year", "whitsun", "ascension", "national")
AHEAD_COLUMNS = [
    "days_to_next_off_scaled",
    "next_off_closed",
    "off_run_ahead",
    *[f"next_off_{g}" for g in AHEAD_GROUPS],
]


class TFTForecaster:
    def __init__(self, spec: Any) -> None:
        self.name: str = spec.label
        self.params = {**TFT_DEFAULTS, **spec.params}

    @property
    def futr_columns(self) -> list[str]:
        return [*FUTR_COLUMNS, *(AHEAD_COLUMNS if self.params["holiday_ahead"] else [])]

    def _frames(self, ctx: ForecastContext) -> tuple[pd.DataFrame, pd.DataFrame, list[str]]:
        h = self.params["h"]
        series = daily_series(ctx)
        exog = known_ahead_exog(ctx.calendar)
        exog["dow_sin"] = np.sin(2 * np.pi * exog["dow"] / 7)
        exog["dow_cos"] = np.cos(2 * np.pi * exog["dow"] / 7)
        if self.params["holiday_ahead"]:
            exog = exog.merge(_ahead_exog(ctx.calendar), on=["warehouse", "date"], how="left")
        train = series.merge(exog, on=["warehouse", "date"], how="left")
        hist_cols: list[str] = []
        if self.params["use_user_activity"]:
            ua = ctx.history[["warehouse", "date", "user_activity_2"]]
            train = train.merge(ua, on=["warehouse", "date"], how="left")
            train["user_activity_2"] = train.groupby("warehouse")["user_activity_2"].transform(
                lambda s: s.interpolate(limit_direction="both")
            )
            hist_cols = ["user_activity_2"]
        future_dates = pd.date_range(ctx.cutoff + pd.Timedelta(days=1), periods=h)
        futr = exog[
            exog["date"].isin(future_dates) & exog["warehouse"].isin(train["warehouse"].unique())
        ]
        rename = {"warehouse": "unique_id", "date": "ds"}
        cols = self.futr_columns
        train = train.rename(columns=rename)[["unique_id", "ds", "y", *cols, *hist_cols]]
        futr = futr.rename(columns=rename)[["unique_id", "ds", *cols]]
        return train, futr, hist_cols

    def fit_predict(self, ctx: ForecastContext) -> pd.DataFrame:
        os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
        for name in ("pytorch_lightning", "lightning", "lightning.pytorch", "lightning_fabric"):
            logging.getLogger(name).setLevel(logging.ERROR)
        from neuralforecast import NeuralForecast
        from neuralforecast.models import TFT

        p = self.params
        horizon = (ctx.targets["date"].max() - ctx.cutoff).days
        if horizon > p["h"]:
            raise ValueError(f"TFT was configured for h={p['h']} but targets need {horizon} days")
        train, futr, hist_cols = self._frames(ctx)
        model = TFT(
            h=p["h"],
            input_size=p["input_size"],
            hidden_size=p["hidden_size"],
            n_head=p["n_head"],
            dropout=p["dropout"],
            learning_rate=p["learning_rate"],
            max_steps=p["max_steps"],
            batch_size=p["batch_size"],
            windows_batch_size=p["windows_batch_size"],
            scaler_type=p["scaler_type"],
            random_seed=p["random_seed"],
            futr_exog_list=self.futr_columns,
            hist_exog_list=hist_cols,
            start_padding_enabled=True,
            enable_progress_bar=False,
            enable_model_summary=False,
            logger=False,
            enable_checkpointing=False,
        )
        nf = NeuralForecast(models=[model], freq="D")
        nf.fit(df=train)
        fc = nf.predict(futr_df=futr).reset_index(drop=False)
        dense = pd.DataFrame(
            {
                "warehouse": fc["unique_id"].to_numpy(),
                "date": pd.to_datetime(fc["ds"]).to_numpy(),
                "yhat": np.clip(fc["TFT"].to_numpy(), 0, None),
            }
        )
        return pick_targets(dense, ctx.targets)


def _ahead_exog(calendar: pd.DataFrame) -> pd.DataFrame:
    """Upcoming-day-off regressors in a form a neural network digests (scaled, one-hot)."""
    from forecast_to_floor.forecast.features.calendar import (
        NEAR_DAYS_CAP,
        calendar_features,
        holiday_ahead_features,
    )

    ahead = holiday_ahead_features(calendar)
    near = calendar_features(calendar)[["warehouse", "date", "days_to_next_off"]]
    out = ahead[["warehouse", "date", "next_off_closed"]].merge(near, on=["warehouse", "date"])
    out["days_to_next_off_scaled"] = out.pop("days_to_next_off") / NEAR_DAYS_CAP
    out["off_run_ahead"] = ahead["off_run_ahead"].to_numpy() / 4.0
    group = ahead["next_off_group"].astype(str).to_numpy()
    for g in AHEAD_GROUPS:
        out[f"next_off_{g}"] = (group == g).astype(float)
    return out
