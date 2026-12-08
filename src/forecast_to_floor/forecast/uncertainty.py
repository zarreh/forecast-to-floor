"""Forecast uncertainty from backtest residuals: demand scenarios and prediction intervals.

Residuals are taken in logs, ``r = log(y / ŷ)``, from the tuning backtests of the chosen setup and
split into two parts:

* a **level error** per (origin, warehouse): the mean residual over the window. It is persistent
  (a forecast that starts too low stays too low), so it is decomposed into a component common to
  all warehouses (the whole market moved) and a warehouse-specific one, each modelled as normal;
* **daily noise**: residual minus its level error, bootstrapped from the same horizon week.

A scenario multiplies the point forecast by ``exp(common + specific_w + noise_{w,d})``. Sampling
many scenarios gives correlated demand paths for the stochastic staffing model, and their
quantiles give prediction intervals.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class ErrorModel:
    """Residual-based error model: a common level error, a warehouse-specific level error
    and daily noise pooled by horizon week.

    Attributes:
        common_mean: Mean of the market-wide level error (log scale).
        common_sd: Its standard deviation across origins.
        specific_sd: Standard deviation of the warehouse-specific level error.
        noise: Horizon week to the pool of daily log deviations.
    """

    common_mean: float
    common_sd: float
    specific_sd: float
    noise: dict[int, np.ndarray]  # horizon week -> pool of daily log deviations

    @classmethod
    def fit(cls, pred: pd.DataFrame) -> ErrorModel:
        """Fit on backtest predictions (origin, warehouse, horizon, y, yhat)."""
        df = pred.assign(r=np.log(pred["y"] / pred["yhat"]))
        df = df[np.isfinite(df["r"])]
        level = df.groupby(["origin", "warehouse"])["r"].mean().rename("level")
        common = level.groupby("origin").mean()
        specific = level - level.index.get_level_values("origin").map(common).to_numpy()
        df = df.join(level, on=["origin", "warehouse"])
        df["noise"] = df["r"] - df["level"]
        week = ((df["horizon"] - 1) // 7 + 1).clip(upper=9)
        noise = {int(k): g.to_numpy() for k, g in df["noise"].groupby(week)}
        return cls(
            common_mean=float(common.mean()),
            common_sd=float(common.std(ddof=1)),
            specific_sd=float(specific.std(ddof=1)),
            noise=noise,
        )

    def sample(
        self, forecast: pd.DataFrame, n: int, seed: int = 0, center: bool = True
    ) -> pd.DataFrame:
        """Scenarios for a point forecast (warehouse, date, horizon, yhat).

        ``center=True`` drops the historical mean bias so scenarios are centred on the forecast.
        Returns ``scenario, warehouse, date, horizon, orders``.
        """
        rng = np.random.default_rng(seed)
        warehouses = sorted(forecast["warehouse"].unique())
        w_idx = forecast["warehouse"].map({w: i for i, w in enumerate(warehouses)}).to_numpy()
        week = ((forecast["horizon"].to_numpy() - 1) // 7 + 1).clip(max=max(self.noise))
        mean = 0.0 if center else self.common_mean
        out = []
        for s in range(n):
            common = rng.normal(mean, self.common_sd)
            specific = rng.normal(0.0, self.specific_sd, len(warehouses))[w_idx]
            noise = np.array([rng.choice(self.noise[int(k)]) for k in week])
            out.append(
                pd.DataFrame(
                    {
                        "scenario": s,
                        "warehouse": forecast["warehouse"].to_numpy(),
                        "date": forecast["date"].to_numpy(),
                        "horizon": forecast["horizon"].to_numpy(),
                        "orders": forecast["yhat"].to_numpy() * np.exp(common + specific + noise),
                    }
                )
            )
        return pd.concat(out, ignore_index=True)


def intervals(
    scenarios: pd.DataFrame, quantiles: tuple[float, ...] = (0.1, 0.5, 0.9)
) -> pd.DataFrame:
    """Per (warehouse, date) quantiles of scenario orders, as columns ``p10``, ``p50``, ..."""
    grouped = scenarios.groupby(["warehouse", "date"])["orders"]
    q = pd.concat({f"p{round(p * 100)}": grouped.quantile(p) for p in quantiles}, axis=1)
    return q.reset_index()


def coverage(pred: pd.DataFrame, bands: pd.DataFrame, lo: str = "p10", hi: str = "p90") -> float:
    """Share of actuals inside [lo, hi]."""
    m = pred.merge(bands, on=["warehouse", "date"])
    return float(((m["y"] >= m[lo]) & (m["y"] <= m[hi])).mean())
