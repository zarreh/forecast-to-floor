"""Per-warehouse statistical models: AutoARIMA with regressors, and Prophet.

Both are fitted on log orders over a regular daily grid (closed days interpolated) with the same
known-ahead regressors, then the requested target rows are picked from the dense forecast.
"""

from __future__ import annotations

import logging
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

ARIMA_DEFAULTS: dict[str, Any] = {"season_length": 7, "max_history_days": 730, "fourier": True}
PROPHET_DEFAULTS: dict[str, Any] = {
    "changepoint_prior_scale": 0.05,
    "seasonality_prior_scale": 10.0,
    "holidays_prior_scale": 10.0,
    "yearly_seasonality": 10,
    # Yearly seasonality needs history: below this many days it is switched off.
    "min_days_for_yearly": 400,
    "max_history_days": None,
}


def _horizon_frame(ctx: ForecastContext) -> tuple[pd.DatetimeIndex, int]:
    end = ctx.targets["date"].max()
    future = pd.date_range(ctx.cutoff + pd.Timedelta(days=1), end)
    return future, len(future)


class ArimaForecaster:
    """AutoARIMA (statsforecast) per warehouse on log orders with weekly seasonality.

    Regressors: holiday / closure flags, days around them, Christmas and Easter windows, and
    (optionally) two annual Fourier pairs for yearly seasonality.
    """

    def __init__(self, spec: Any) -> None:
        self.name: str = spec.label
        self.params = {**ARIMA_DEFAULTS, **spec.params}

    def _exog_cols(self) -> list[str]:
        cols = list(EXOG_COLUMNS)
        if self.params["fourier"]:
            cols += ["year_sin1", "year_cos1", "year_sin2", "year_cos2"]
        return cols

    def fit_predict(self, ctx: ForecastContext) -> pd.DataFrame:
        from statsforecast import StatsForecast
        from statsforecast.models import AutoARIMA

        series = daily_series(ctx, self.params["max_history_days"])
        exog = known_ahead_exog(ctx.calendar)
        future_dates, h = _horizon_frame(ctx)
        cols = self._exog_cols()
        out = []
        for wh in ctx.targets["warehouse"].unique():
            hist = series[series["warehouse"] == wh].merge(exog, on=["warehouse", "date"])
            fut = exog[(exog["warehouse"] == wh) & exog["date"].isin(future_dates)]
            use = [c for c in cols if hist[c].std() > 0]
            train = hist.rename(columns={"warehouse": "unique_id", "date": "ds"})
            train = train.assign(y=np.log(train["y"]))[["unique_id", "ds", "y", *use]]
            x_future = fut.rename(columns={"warehouse": "unique_id", "date": "ds"})
            x_future = x_future[["unique_id", "ds", *use]]
            sf = StatsForecast(
                models=[AutoARIMA(season_length=self.params["season_length"])], freq="D"
            )
            fc = sf.forecast(df=train, h=h, X_df=x_future)
            out.append(
                pd.DataFrame(
                    {"warehouse": wh, "date": fc["ds"].to_numpy(), "yhat": np.exp(fc["AutoARIMA"])}
                )
            )
        return pick_targets(pd.concat(out, ignore_index=True), ctx.targets)


class ProphetForecaster:
    """Prophet per warehouse on log orders (additive in logs = multiplicative effects).

    Named holidays come from the calendar (with a one-day window either side); closures, school
    holidays and the Christmas rush enter as regressors. Yearly seasonality is switched off for
    warehouses with less than ``min_days_for_yearly`` of history, where it extrapolates badly.
    """

    def __init__(self, spec: Any) -> None:
        self.name: str = spec.label
        self.params = {**PROPHET_DEFAULTS, **spec.params}

    def fit_predict(self, ctx: ForecastContext) -> pd.DataFrame:
        from prophet import Prophet

        logging.getLogger("cmdstanpy").setLevel(logging.ERROR)
        logging.getLogger("prophet").setLevel(logging.WARNING)

        hist_all = ctx.history.assign(y=np.log(ctx.history["orders"]))
        if self.params["max_history_days"]:
            start = ctx.cutoff - pd.Timedelta(days=self.params["max_history_days"])
            hist_all = hist_all[hist_all["date"] > start]
        exog = known_ahead_exog(ctx.calendar)
        regressors = ["shops_closed", "school_holidays", "winter_school_holidays", "xmas_rush"]
        future_dates, _ = _horizon_frame(ctx)
        cal = ctx.calendar
        out = []
        for wh in ctx.targets["warehouse"].unique():
            hols = cal.loc[
                (cal["warehouse"] == wh) & cal["holiday_name"].notna(), ["date", "holiday_name"]
            ].rename(columns={"date": "ds", "holiday_name": "holiday"})
            hols = hols.assign(lower_window=-1, upper_window=1)
            ex = exog[exog["warehouse"] == wh]
            train = hist_all[hist_all["warehouse"] == wh].merge(ex, on=["warehouse", "date"])
            history_days = (ctx.cutoff - train["date"].min()).days
            yearly = (
                self.params["yearly_seasonality"]
                if history_days >= self.params["min_days_for_yearly"]
                else False
            )
            model = Prophet(
                changepoint_prior_scale=self.params["changepoint_prior_scale"],
                seasonality_prior_scale=self.params["seasonality_prior_scale"],
                holidays_prior_scale=self.params["holidays_prior_scale"],
                yearly_seasonality=yearly,
                weekly_seasonality=True,
                daily_seasonality=False,
                holidays=hols,
            )
            for r in regressors:
                if train[r].std() > 0:
                    model.add_regressor(r)
            model.fit(train.rename(columns={"date": "ds"})[["ds", "y", *regressors]])
            fut = ex[ex["date"].isin(future_dates)].rename(columns={"date": "ds"})
            fc = model.predict(fut[["ds", *regressors]])
            out.append(
                pd.DataFrame(
                    {"warehouse": wh, "date": fc["ds"].to_numpy(), "yhat": np.exp(fc["yhat"])}
                )
            )
        return pick_targets(pd.concat(out, ignore_index=True), ctx.targets)
