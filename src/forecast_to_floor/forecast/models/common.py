"""Helpers shared by the per-series models (ARIMA, Prophet, TFT)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from forecast_to_floor.forecast.features.calendar import calendar_features
from forecast_to_floor.forecast.panel import ForecastContext

EXOG_COLUMNS = [
    "holiday",
    "shops_closed",
    "school_holidays",
    "winter_school_holidays",
    "off_next1",
    "off_prev1",
    "xmas_rush",
    "xmas_eve",
    "new_year",
    "easter_window",
]


def daily_series(ctx: ForecastContext, max_days: int | None = None) -> pd.DataFrame:
    """Long frame ``warehouse, date, y, observed`` on a regular daily grid up to the cutoff.

    Closed days are filled by log-linear interpolation so that models needing a regular grid
    see a smooth series; ``observed`` marks real data points.
    """
    frames = []
    for wh, g in ctx.history.groupby("warehouse"):
        s = g.set_index("date")["orders"]
        idx = pd.date_range(s.index.min(), ctx.cutoff)
        if max_days is not None:
            idx = idx[-max_days:]
        s = s.reindex(idx)
        observed = s.notna()
        filled = np.exp(np.log(s).interpolate(limit_direction="both"))
        frames.append(
            pd.DataFrame(
                {"warehouse": wh, "date": idx, "y": filled.to_numpy(), "observed": observed}
            )
        )
    return pd.concat(frames, ignore_index=True)


def known_ahead_exog(calendar: pd.DataFrame) -> pd.DataFrame:
    """Compact set of known-ahead regressors for every (warehouse, date) in the calendar."""
    f = calendar_features(calendar)
    out = f[["warehouse", "date"]].copy()
    for col in ["holiday", "shops_closed", "school_holidays", "winter_school_holidays"]:
        out[col] = f[col]
    out["off_next1"] = f["off_next1"]
    out["off_prev1"] = f["off_prev1"]
    xmas = f["days_from_xmas_eve"]
    out["xmas_rush"] = xmas.between(-3, -1).astype(float)
    out["xmas_eve"] = (xmas == 0).astype(float)
    out["new_year"] = (f["holiday_group"] == "new_year").astype(float)
    out["easter_window"] = f["days_from_easter"].between(-3, 1).astype(float)
    out["dow"] = f["dow"]
    out["year_sin1"], out["year_cos1"] = f["year_sin1"], f["year_cos1"]
    out["year_sin2"], out["year_cos2"] = f["year_sin2"], f["year_cos2"]
    return out


def pick_targets(forecast: pd.DataFrame, targets: pd.DataFrame) -> pd.DataFrame:
    """Keep only requested (warehouse, date) rows from a dense forecast."""
    out = targets.merge(
        forecast[["warehouse", "date", "yhat"]], on=["warehouse", "date"], how="left"
    )
    return out
