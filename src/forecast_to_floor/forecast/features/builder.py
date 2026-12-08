"""Training and prediction frames for direct multi-horizon models.

Every row is a triple (warehouse, origin *o*, target date *d*) with horizon ``h = d - o``:

* **history features** are computed from data up to *o* only (rolling levels, same-weekday
  profiles, year-ago values, lagged user activity), scale-free (divided by the origin level);
* **calendar features** describe *d* and use known-ahead columns only;
* the **target** is ``orders[d]`` in the configured transform (by default ``orders / level(o)``).

Training rows come from many historical sub-origins inside the history (every
``origin_stride`` days); prediction rows use the real cutoff as origin. Because each row only
looks back from its own origin, the same code builds both without leakage.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict

from forecast_to_floor.data.load import COUNTRY_BY_CITY
from forecast_to_floor.forecast.features.calendar import (
    AHEAD_GROUP_CATEGORIES,
    KNOWN_AHEAD_FLAGS,
    calendar_features,
    holiday_ahead_features,
)
from forecast_to_floor.forecast.panel import ForecastContext

FeatureGroup = Literal[
    "calendar",
    "holiday",
    "history",
    "yoy",
    "user_activity",
    "static",
    "holiday_ahead",
    "holiday_event",
    "young",
    "young_age",
    "trend",
]
# The default set. The Round 5 groups (holiday_ahead, holiday_event, young, young_age, trend)
# are opt-in so
# that earlier rounds' stored specs keep producing exactly the same features.
ALL_GROUPS: tuple[FeatureGroup, ...] = (
    "calendar",
    "holiday",
    "history",
    "yoy",
    "user_activity",
    "static",
)
TargetMode = Literal["ratio", "log_ratio", "raw", "log"]

GROUP_COLUMNS: dict[str, list[str]] = {
    "calendar": [
        "dow",
        "dom",
        "month",
        "week_of_year",
        "days_to_month_end",
        *[f"year_{f}{k}" for k in (1, 2, 3) for f in ("sin", "cos")],
    ],
    "holiday": [
        *KNOWN_AHEAD_FLAGS,
        "holiday_group",
        "days_to_next_off",
        "days_since_prev_off",
        "off_next1",
        "off_prev1",
        "off_next3",
        "off_prev3",
        "days_from_easter",
        "days_from_xmas_eve",
    ],
    "history": [
        "lvl7_ratio",
        "lvl28_ratio",
        "lvl91_ratio",
        "cv28",
        "trend28",
        "last_ratio",
        "sdow4_ratio",
        "sdow8_ratio",
        "origin_dow",
    ],
    "yoy": ["yoy_ratio", "yoy_ratio_smooth", "yoy2_ratio", "yoy_growth"],
    "user_activity": ["ua1_momentum", "ua2_momentum", "ua2_per_order"],
    "static": ["warehouse", "country"],
    "holiday_ahead": [
        "next_off_group",
        "next_off_closed",
        "days_to_next_closed",
        "off_run_ahead",
    ],
    "holiday_event": ["event_ly_ratio"],
    "young": ["wh_age_days", "trend91"],
    # The two halves of ``young``, for ablation.
    "young_age": ["wh_age_days"],
    "trend": ["trend91"],
}
CATEGORICAL = ("warehouse", "country", "holiday_group", "next_off_group")
DISRUPTION_FLAGS = ["shutdown", "mini_shutdown", "blackout", "frankfurt_shutdown"]
YEAR = 364  # 52 weeks: same weekday one year back


class FeatureConfig(BaseModel):
    """Feature and target settings; every group can be switched off for ablations.

    Attributes:
        horizon_days: Longest horizon in a training row (61).
        origin_stride: Days between training sub-origins.
        min_origin_history_days: History a sub-origin needs.
        train_window_days: Optional cap on the history used for training.
        level_window: Days in the level that normalises the target.
        groups: Feature groups to include (calendar, holiday, history, yoy,
            user_activity, static).
        target: ``ratio`` (orders / level), ``log_ratio``, ``raw`` or ``log``.
        drop_disrupted_targets: Drop training targets on disrupted days.
        recency_halflife_days: Half-life of the row weights, or ``None``.
        recency_halflife_young_days: Half-life applied instead to warehouses younger than
            ``young_age_days`` at the cutoff, or ``None`` to treat all warehouses alike.
        young_age_days: Age (days of history at the cutoff) below which a warehouse is young.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    horizon_days: int = 61
    origin_stride: int = 3
    min_origin_history_days: int = 28
    train_window_days: int | None = None
    level_window: int = 14
    groups: tuple[FeatureGroup, ...] = ALL_GROUPS
    target: TargetMode = "ratio"
    drop_disrupted_targets: bool = True
    recency_halflife_days: float | None = None
    recency_halflife_young_days: float | None = None
    young_age_days: int = 900


@dataclass(frozen=True)
class FeatureFrame:
    """Design matrix, target, row keys, origin level and sample weights."""

    keys: pd.DataFrame  # warehouse, origin, date, horizon
    X: pd.DataFrame
    y: np.ndarray | None  # transformed target (None for prediction rows)
    weight: np.ndarray
    level: np.ndarray  # origin level used to (de)normalise

    @property
    def categorical(self) -> list[str]:
        """Names of the columns that are categorical."""
        return [c for c in CATEGORICAL if c in self.X.columns]


class FeatureBuilder:
    """Turns a :class:`~forecast_to_floor.forecast.panel.ForecastContext` into rows for a
    global direct multi-horizon model.

    Training rows come from historical sub-origins inside the history, prediction rows
    from the real cutoff; each row looks back from its own origin only.
    """

    def __init__(self, cfg: FeatureConfig | None = None) -> None:
        self.cfg = cfg or FeatureConfig()

    @property
    def columns(self) -> list[str]:
        """Names of the feature columns for the configured groups."""
        return ["horizon", *[c for g in self.cfg.groups for c in GROUP_COLUMNS[g]]]

    # ------------------------------------------------------------------ public API
    def build(self, ctx: ForecastContext) -> tuple[FeatureFrame, FeatureFrame]:
        """Return (training frame, prediction frame) for ``ctx``."""
        state = _OriginState.from_context(ctx, self.cfg.level_window)
        train_idx = self._training_index(state)
        pred_idx = self._prediction_index(state, ctx.targets)
        train = self._frame(state, ctx, *train_idx, training=True)
        pred = self._frame(state, ctx, *pred_idx, training=False)
        return train, pred

    def inverse(self, yhat: np.ndarray, level: np.ndarray) -> np.ndarray:
        """Map model outputs back to orders.

        Args:
            yhat: Predictions in target units.
            level: The origin level of each row.
        """
        mode = self.cfg.target
        if mode == "ratio":
            out = yhat * level
        elif mode == "log_ratio":
            out = np.exp(yhat) * level
        elif mode == "raw":
            out = yhat
        else:
            out = np.exp(yhat)
        return np.asarray(np.clip(out, 0.0, None), dtype=float)

    # ------------------------------------------------------------------ indices
    def _training_index(self, s: _OriginState) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        cfg = self.cfg
        last = s.n_dates - 1
        io_all = np.arange(last - 1, -1, -cfg.origin_stride)
        if cfg.train_window_days is not None:
            io_all = io_all[io_all >= last - cfg.train_window_days]
        horizons = np.arange(1, cfg.horizon_days + 1)
        ios, ids, js = [], [], []
        for j in range(s.n_wh):
            first = s.first_obs[j]
            if first < 0:
                continue
            io = io_all[io_all >= first + cfg.min_origin_history_days]
            grid_o, grid_h = np.meshgrid(io, horizons, indexing="ij")
            o, d = grid_o.ravel(), (grid_o + grid_h).ravel()
            keep = d <= last
            o, d = o[keep], d[keep]
            keep = ~np.isnan(s.orders[d, j])
            ios.append(o[keep])
            ids.append(d[keep])
            js.append(np.full(keep.sum(), j))
        return np.concatenate(ios), np.concatenate(ids), np.concatenate(js)

    def _prediction_index(
        self, s: _OriginState, targets: pd.DataFrame
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        ids = (targets["date"] - s.start).dt.days.to_numpy()
        js = targets["warehouse"].map(s.wh_index).to_numpy()
        if np.isnan(js.astype(float)).any():
            raise ValueError("Targets contain a warehouse that is not in the calendar")
        ios = np.full(len(targets), s.n_dates - 1)
        return ios, ids, js.astype(int)

    # ------------------------------------------------------------------ assembly
    def _frame(
        self,
        s: _OriginState,
        ctx: ForecastContext,
        io: np.ndarray,
        id_: np.ndarray,
        j: np.ndarray,
        training: bool,
    ) -> FeatureFrame:
        cfg = self.cfg
        level = s.at(s.level, io, j)
        origin = s.start + pd.to_timedelta(io, unit="D")
        date = s.start + pd.to_timedelta(id_, unit="D")
        warehouse = np.asarray(s.warehouses)[j]
        h = id_ - io
        feats: dict[str, np.ndarray] = {"horizon": h.astype(float)}
        groups = set(cfg.groups)

        if "history" in groups:
            feats["lvl7_ratio"] = s.at(s.lvl7, io, j) / level
            feats["lvl28_ratio"] = s.at(s.lvl28, io, j) / level
            feats["lvl91_ratio"] = s.at(s.lvl91, io, j) / level
            feats["cv28"] = s.at(s.std28, io, j) / s.at(s.lvl28, io, j)
            feats["trend28"] = s.at(s.lvl28, io, j) / s.at(s.lvl28, io - 28, j)
            feats["last_ratio"] = s.at(s.orders, io, j) / level
            same_dow = io - ((-h) % 7)
            feats["sdow4_ratio"] = s.at(s.sdow4, same_dow, j) / level
            feats["sdow8_ratio"] = s.at(s.sdow8, same_dow, j) / level
            feats["origin_dow"] = origin.day_of_week.to_numpy().astype(float)
        if "yoy" in groups:
            level_ly = s.at(s.level, io - YEAR, j)
            feats["yoy_ratio"] = s.at(s.orders, id_ - YEAR, j) / level_ly
            feats["yoy_ratio_smooth"] = s.at(s.smooth3, id_ - YEAR, j) / level_ly
            feats["yoy2_ratio"] = s.at(s.orders, id_ - 2 * YEAR, j) / s.at(
                s.level, io - 2 * YEAR, j
            )
            feats["yoy_growth"] = level / level_ly
        if "user_activity" in groups:
            feats["ua1_momentum"] = s.at(s.ua1_7, io, j) / s.at(s.ua1_28, io, j)
            feats["ua2_momentum"] = s.at(s.ua2_7, io, j) / s.at(s.ua2_28, io, j)
            feats["ua2_per_order"] = (s.at(s.ua2_14, io, j) / level) / s.at(
                s.ua2_per_order_91, io, j
            )

        if groups & {"young", "young_age"}:
            feats["wh_age_days"] = (io - s.first_obs[j]).astype(float)
        if groups & {"young", "trend"}:
            feats["trend91"] = s.at(s.lvl91, io, j) / s.at(s.lvl91, io - 91, j)
        if groups & {"holiday_ahead", "holiday_event"}:
            ahead = s.ahead_feats.reindex(pd.MultiIndex.from_arrays([warehouse, date]))
        if "holiday_ahead" in groups:
            for c in ("next_off_closed", "days_to_next_closed", "off_run_ahead"):
                feats[c] = ahead[c].to_numpy(dtype=float)
        if "holiday_event" in groups:
            feats["event_ly_ratio"] = self._event_ly_ratio(s, ahead, io, j)

        X = pd.DataFrame(feats)
        if "holiday_ahead" in groups:
            X["next_off_group"] = pd.Categorical(
                ahead["next_off_group"].astype(str).to_numpy(), categories=AHEAD_GROUP_CATEGORIES
            )
        if groups & {"calendar", "holiday"}:
            cal = s.calendar_feats.reindex(pd.MultiIndex.from_arrays([warehouse, date]))
            cal_cols = [c for g in ("calendar", "holiday") if g in groups for c in GROUP_COLUMNS[g]]
            for c in cal_cols:
                X[c] = cal[c].to_numpy()
            if "holiday_group" in X:
                X["holiday_group"] = pd.Categorical(
                    X["holiday_group"], categories=s.holiday_categories
                )
        if "static" in groups:
            X["warehouse"] = pd.Categorical(warehouse, categories=s.warehouses)
            X["country"] = pd.Categorical(
                [COUNTRY_BY_CITY.get(w.split("_")[0], "other") for w in warehouse],
                categories=[*sorted(set(COUNTRY_BY_CITY.values())), "other"],
            )
        X = X[self.columns].replace([np.inf, -np.inf], np.nan)

        keys = pd.DataFrame({"warehouse": warehouse, "origin": origin, "date": date, "horizon": h})
        weight = np.ones(len(X))
        y = None
        if training:
            actual = s.at(s.orders, id_, j)
            keep = np.isfinite(level) & (level > 0)
            if cfg.drop_disrupted_targets:
                keep &= ~s.disrupted[id_, j]
            y = self._transform(actual, level)
            keep &= np.isfinite(y)
            age = (s.n_dates - 1 - id_).astype(float)
            if cfg.recency_halflife_days:
                weight = 0.5 ** (age / cfg.recency_halflife_days)
            if cfg.recency_halflife_young_days:
                young = (s.n_dates - 1 - s.first_obs[j]) < cfg.young_age_days
                weight = np.where(young, 0.5 ** (age / cfg.recency_halflife_young_days), weight)
            X, keys = X[keep].reset_index(drop=True), keys[keep].reset_index(drop=True)
            y, weight, level = y[keep], weight[keep], level[keep]
        return FeatureFrame(keys=keys, X=X, y=y, weight=weight, level=level)

    @staticmethod
    def _event_ly_ratio(
        s: _OriginState, ahead: pd.DataFrame, io: np.ndarray, j: np.ndarray
    ) -> np.ndarray:
        """Orders on the aligned day around the same holiday last year, over the level shortly
        before that holiday. NaN unless the aligned day is on or before the row's own origin."""
        ly = (pd.to_datetime(ahead["event_ly_date"]) - s.start).dt.days.to_numpy(dtype=float)
        anchor = (pd.to_datetime(ahead["event_ly_anchor"]) - s.start).dt.days.to_numpy(dtype=float)
        known = np.isfinite(ly) & np.isfinite(anchor) & (ly <= io)
        ly_i = np.where(known, ly, -1).astype(int)
        anchor_i = np.where(known, anchor, -1).astype(int)
        ratio = s.at(s.orders, ly_i, j) / s.at(s.lvl28, anchor_i, j)
        return np.where(known, ratio, np.nan)

    def _transform(self, y: np.ndarray, level: np.ndarray) -> np.ndarray:
        mode = self.cfg.target
        with np.errstate(divide="ignore", invalid="ignore"):
            if mode == "ratio":
                out = y / level
            elif mode == "log_ratio":
                out = np.log(y / level)
            elif mode == "raw":
                out = y
            else:
                out = np.log(y)
        return np.asarray(out, dtype=float)


@dataclass
class _OriginState:
    """Wide (date x warehouse) arrays of everything known at the cutoff."""

    start: pd.Timestamp
    n_dates: int
    warehouses: list[str]
    wh_index: dict[str, int]
    first_obs: np.ndarray
    orders: np.ndarray
    level: np.ndarray
    lvl7: np.ndarray
    lvl28: np.ndarray
    lvl91: np.ndarray
    std28: np.ndarray
    smooth3: np.ndarray
    sdow4: np.ndarray
    sdow8: np.ndarray
    ua1_7: np.ndarray
    ua1_28: np.ndarray
    ua2_7: np.ndarray
    ua2_14: np.ndarray
    ua2_28: np.ndarray
    ua2_per_order_91: np.ndarray
    disrupted: np.ndarray
    calendar_feats: pd.DataFrame
    ahead_feats: pd.DataFrame
    holiday_categories: list[str]

    @classmethod
    def from_context(cls, ctx: ForecastContext, level_window: int) -> _OriginState:
        hist = ctx.history
        warehouses = sorted(ctx.calendar["warehouse"].unique())
        start = hist["date"].min()
        dates = pd.date_range(start, ctx.cutoff)

        def wide(col: str) -> pd.DataFrame:
            return hist.pivot(index="date", columns="warehouse", values=col).reindex(
                index=dates, columns=warehouses
            )

        orders = wide("orders")
        level = orders.rolling(level_window, min_periods=3).mean().ffill(limit=14)
        ua1, ua2 = wide("user_activity_1"), wide("user_activity_2")
        ua2_per_order = ua2.rolling(14, min_periods=3).mean() / level

        cal = ctx.calendar
        past = cal[cal["date"] <= ctx.cutoff]
        disrupted = (
            past.assign(flag=past[DISRUPTION_FLAGS].fillna(False).astype(bool).any(axis=1))
            .pivot(index="date", columns="warehouse", values="flag")
            .reindex(index=dates, columns=warehouses)
            .fillna(False)
            .astype(bool)
        )
        cal_feats = calendar_features(cal).set_index(["warehouse", "date"])
        first_obs = np.array(
            [
                int(np.argmax(orders[w].notna().to_numpy())) if orders[w].notna().any() else -1
                for w in warehouses
            ]
        )
        return cls(
            start=start,
            n_dates=len(dates),
            warehouses=warehouses,
            wh_index={w: i for i, w in enumerate(warehouses)},
            first_obs=first_obs,
            orders=orders.to_numpy(),
            level=level.to_numpy(),
            lvl7=orders.rolling(7, min_periods=3).mean().to_numpy(),
            lvl28=orders.rolling(28, min_periods=7).mean().to_numpy(),
            lvl91=orders.rolling(91, min_periods=21).mean().to_numpy(),
            std28=orders.rolling(28, min_periods=7).std().to_numpy(),
            smooth3=orders.rolling(3, center=True, min_periods=1).mean().to_numpy(),
            sdow4=_same_weekday_mean(orders, 4),
            sdow8=_same_weekday_mean(orders, 8),
            ua1_7=ua1.rolling(7, min_periods=3).mean().to_numpy(),
            ua1_28=ua1.rolling(28, min_periods=7).mean().to_numpy(),
            ua2_7=ua2.rolling(7, min_periods=3).mean().to_numpy(),
            ua2_14=ua2.rolling(14, min_periods=3).mean().to_numpy(),
            ua2_28=ua2.rolling(28, min_periods=7).mean().to_numpy(),
            ua2_per_order_91=ua2_per_order.rolling(91, min_periods=21).mean().to_numpy(),
            disrupted=disrupted.to_numpy(),
            calendar_feats=cal_feats,
            ahead_feats=holiday_ahead_features(cal).set_index(["warehouse", "date"]),
            holiday_categories=list(cal_feats["holiday_group"].cat.categories),
        )

    @property
    def n_wh(self) -> int:
        return len(self.warehouses)

    def at(self, arr: np.ndarray, rows: np.ndarray, cols: np.ndarray) -> np.ndarray:
        """``arr[rows, cols]`` with NaN for rows outside the observed range."""
        rows = np.asarray(rows)
        ok = (rows >= 0) & (rows < arr.shape[0])
        out = np.full(rows.shape, np.nan)
        out[ok] = arr[rows[ok], np.asarray(cols)[ok]]
        return out


def _same_weekday_mean(wide: pd.DataFrame, weeks: int) -> np.ndarray:
    """Mean of the last ``weeks`` same-weekday observations ending at each date (NaN-aware)."""
    stacked = np.stack([wide.shift(7 * k).to_numpy() for k in range(weeks)])
    total = np.nansum(stacked, axis=0)
    count = np.sum(~np.isnan(stacked), axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(count > 0, total / count, np.nan)
