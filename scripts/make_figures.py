"""Generate the documentation figures from the Postgres database.

Every number plotted comes from the database (``core``, ``forecast``, ``optim``); the only
exception is the flexibility sensitivity, whose recourse-limited re-solves are heavy MILPs, so
its documented results (``scripts/vss_sensitivity.py``) are reused and labelled as such.

    make figures                                  # all figures, light and dark
    uv run python scripts/make_figures.py --only final-forecast

Output: ``docs/assets/figures/<name>-light.png`` and ``<name>-dark.png`` (PNG at 2x). The run is
deterministic: the same database gives the same figures.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from functools import cached_property

import matplotlib as mpl
import numpy as np
import pandas as pd
from sqlalchemy import Engine, create_engine, text

mpl.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from figstyle import (
    THEMES,
    Theme,
    apply_theme,
    finish,
    holiday_handle,
    holiday_lines,
    legend_tl,
    make_fig,
    pct_axis,
    style_ax,
    thousands_axis,
)
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

from forecast_to_floor import repository as repo
from forecast_to_floor.forecast.final import backtest_predictions
from forecast_to_floor.forecast.uncertainty import ErrorModel, coverage, intervals
from forecast_to_floor.settings import get_settings

FINAL = "r5_ensembles:r5_gbm_tft_both"
R4_FINAL = "r4_ensembles:ens_gbm_tft_mean"
LGB_TUNED = "r3_tuned_lightgbm:lightgbm_tuned"
XGB_TUNED = "r3_tuned_xgboost:xgboost_tuned"
LGB = "r1_families:lightgbm"
XGB = "r1_families:xgboost"
TFT = "r1_families:tft"
ARIMA = "r1_families:arima"
PROPHET = "r1_families:prophet"
NAIVE_WMAPE = 0.071  # same-weekday mean of the last four weeks, all 10 origins (documented)

# Documented results of scripts/vss_sensitivity.py (test period, 100 evaluation scenarios).
FLEXIBILITY = [
    ("Base case\n2 h overtime, full temp pool", 1552, 1506, 17),
    ("1 h overtime\nper shift", 1555, 1522, 2),
    ("1 h overtime,\nhalf the temp pool", 1555, 1542, 4),
    ("No overtime,\nhalf the temp pool", 1565, 1603, 27),
]


class Data:
    """Lazy, cached database reads shared by every figure."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def q(self, sql: str, **params: object) -> pd.DataFrame:
        return pd.read_sql(text(sql), self.engine, params=params)

    @cached_property
    def orders(self) -> pd.DataFrame:
        df = self.q(
            """
            SELECT o.warehouse, o.date, o.orders, c.holiday, c.holiday_name, c.shops_closed,
                   c.school_holidays, c.blackout
            FROM core.daily_orders o JOIN core.calendar c USING (warehouse, date)
            ORDER BY o.warehouse, o.date
            """
        )
        df["date"] = pd.to_datetime(df["date"])
        return df

    @cached_property
    def order_wh(self) -> list[str]:
        mean = self.orders.groupby("warehouse")["orders"].mean()
        return list(mean.sort_values(ascending=False).index)

    @cached_property
    def holidays(self) -> pd.DataFrame:
        df = self.q(
            """
            SELECT warehouse, date, holiday_name FROM core.calendar
            WHERE holiday_name IS NOT NULL ORDER BY date
            """
        )
        df["date"] = pd.to_datetime(df["date"])
        return df

    def holiday_dates(
        self, start: object, end: object, warehouse: str | None = None
    ) -> list[object]:
        h = self.holidays
        if warehouse is not None:
            h = h[h["warehouse"] == warehouse]
        h = h[(h["date"] >= pd.Timestamp(start)) & (h["date"] <= pd.Timestamp(end))]  # type: ignore[arg-type]
        return list(h["date"].drop_duplicates())

    @cached_property
    def runs(self) -> pd.DataFrame:
        return self.q(
            """
            SELECT run_id, round || ':' || setup AS label, round, setup, model_type, split,
                   wmape_mean, wmape_std, wmape_worst, bias_mean, mape_mean, n_origins
            FROM forecast.backtest_run
            """
        )

    def run(self, label: str, split: str) -> pd.Series:
        r = self.runs[(self.runs["label"] == label) & (self.runs["split"] == split)]
        if r.empty:
            raise KeyError(f"no run {label} / {split}")
        return r.iloc[0]

    @cached_property
    def metrics(self) -> pd.DataFrame:
        return self.q(
            """
            SELECT r.round || ':' || r.setup AS label, r.split, m.breakdown, m.key, m.wmape,
                   m.bias, m.mape, m.n
            FROM forecast.backtest_metric m JOIN forecast.backtest_run r USING (run_id)
            """
        )

    def metric(self, label: str, split: str, breakdown: str) -> pd.DataFrame:
        m = self.metrics
        return m[(m["label"] == label) & (m["split"] == split) & (m["breakdown"] == breakdown)]

    @cached_property
    def origins(self) -> pd.DataFrame:
        df = repo.origins(self.engine)
        df["origin"] = pd.to_datetime(df["origin"])
        return df

    def series(self, labels: list[str], origin: str, warehouse: str, split: str) -> pd.DataFrame:
        df = repo.backtest_series(self.engine, labels, origin, warehouse, split)
        df["date"] = pd.to_datetime(df["date"])
        return df

    @cached_property
    def final_fc(self) -> pd.DataFrame:
        df = repo.final_forecast(self.engine)
        df["date"] = pd.to_datetime(df["date"])
        return df

    @cached_property
    def tuning_pred(self) -> pd.DataFrame:
        return backtest_predictions(self.engine, FINAL)

    @cached_property
    def evals(self) -> pd.DataFrame:
        return self.q(
            """
            SELECT p.study, p.kind, p.headcount, e.demand_set, e.roster_cost, e.overtime_cost,
                   e.temp_cost, e.unmet_cost, e.total_cost, e.unmet_hours, e.service_level
            FROM optim.plan_evaluation e JOIN optim.plan p USING (plan_id)
            WHERE e.warehouse = 'ALL'
            """
        )


Fig = Callable[[Theme, Data], None]
FIGURES: dict[str, Fig] = {}


def figure(name: str) -> Callable[[Fig], Fig]:
    def deco(fn: Fig) -> Fig:
        FIGURES[name] = fn
        return fn

    return deco


def _wh_colors(th: Theme, d: Data) -> dict[str, str]:
    return dict(zip(d.order_wh, th.warehouse_colors, strict=False))


# --------------------------------------------------------------------------- 1. levels and growth
@figure("weekly-orders")
def weekly_orders(th: Theme, d: Data) -> None:
    colors = _wh_colors(th, d)
    df = d.orders
    fig, (ax1, ax2) = make_fig(6.6, nrows=2, height_ratios=[1.35, 1], sharex=True)
    xmas = [pd.Timestamp(f"{y}-12-24") for y in range(2020, 2024)]
    for ax in (ax1, ax2):
        style_ax(ax, th)
        holiday_lines(ax, th, xmas)
    for w in d.order_wh:
        s = df[df["warehouse"] == w].set_index("date")["orders"]
        wk = s.resample("W").mean().iloc[1:-1]
        ax1.plot(wk.index, wk.values, color=colors[w], label=w, linewidth=1.3)
        full = s.reindex(pd.date_range(s.index.min(), s.index.max()))
        r28 = full.rolling(28, min_periods=14).mean()
        yoy = r28 / r28.shift(364) - 1
        yoy = yoy[yoy.index >= "2022-01-01"].dropna()
        ax2.plot(yoy.index, yoy.values, color=colors[w], linewidth=1.3)
    ax1.set_ylabel("Mean daily orders (weekly)")
    thousands_axis(ax1)
    handles, labels = ax1.get_legend_handles_labels()
    handles.append(holiday_handle(th))
    labels.append("Christmas Eve")
    ax1.legend(
        handles, labels, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=8, handlelength=1.4,
        columnspacing=1.0, borderaxespad=0.2,
    )  # fmt: skip
    ax1.set_title("Level", loc="left", pad=22)
    ax2.axhline(0, color=th.line, linewidth=0.8)
    ax2.set_ylim(-0.25, 1.0)
    ax2.text(pd.Timestamp("2022-02-01"), 0.93, "Munich_1's ramp-up goes off the scale (up to +300%)",
             fontsize=7.5, color=th.muted, va="top")  # fmt: skip
    pct_axis(ax2)
    ax2.set_ylabel("Year-on-year growth")
    ax2.set_title("Growth: 28-day mean vs the same days a year earlier", loc="left", pad=8)
    ax2.xaxis.set_major_locator(mdates.YearLocator())
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    finish(
        fig, th, "weekly-orders", "Orders by warehouse, December 2020 - March 2024",
        "Every warehouse grows; each year has a summer dip and a pre-Christmas peak",
        "Source: core.daily_orders, core.calendar",
    )  # fmt: skip


# --------------------------------------------------------------------------- 2. day-of-week index
@figure("dow-index")
def dow_index(th: Theme, d: Data) -> None:
    df = d.orders.assign(dow=lambda x: x["date"].dt.day_of_week)
    idx = (
        df.groupby(["warehouse", "dow"])["orders"].mean() / df.groupby("warehouse")["orders"].mean()
    ).unstack()
    idx = idx.reindex(d.order_wh).reindex(columns=range(7))
    counts = df.groupby(["warehouse", "dow"]).size().unstack().reindex(d.order_wh)
    fig, ax = make_fig(3.9)
    cmap = LinearSegmentedColormap.from_list("dow", [th.blue, th.surface, th.primary])
    vals = idx.to_numpy(dtype=float).copy()
    vals[counts.fillna(0).to_numpy() < 10] = np.nan
    ax.imshow(np.ma.masked_invalid(vals), cmap=cmap, vmin=0.7, vmax=1.3, aspect="auto")
    ax.set_xticks(range(7), ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
    ax.set_yticks(range(len(idx)), idx.index)
    ax.tick_params(length=0, labelsize=8.5)
    for s in ax.spines.values():
        s.set_visible(False)
    for i in range(vals.shape[0]):
        for j in range(7):
            v = vals[i, j]
            if np.isnan(v):
                ax.text(j, i, "closed", ha="center", va="center", color=th.muted, fontsize=7.5)
            else:
                ax.text(
                    j, i, f"{v:.2f}", ha="center", va="center", fontsize=8.5, color=th.ink,
                    fontweight="semibold" if v >= 1.06 else "normal",
                )  # fmt: skip
    ax.set_xticks(np.arange(-0.5, 7, 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(idx), 1), minor=True)
    ax.grid(which="minor", color=th.surface, linewidth=2)
    ax.tick_params(which="minor", length=0)
    finish(
        fig, th, "dow-index", "Day-of-week index",
        "Orders on each weekday relative to the warehouse mean (1.00); Friday peaks, "
        "Munich and Frankfurt close on Sundays",
        "Source: core.daily_orders (open days, whole training period)",
    )  # fmt: skip


# --------------------------------------------------------------------------- 3. holiday effects
def _ratio_frame(d: Data) -> pd.DataFrame:
    df = d.orders.copy()
    df["ratio"] = df["orders"] / df.groupby("warehouse")["orders"].transform(
        lambda s: s.rolling(28, center=True, min_periods=7).median()
    )
    g = df.groupby("warehouse")
    df["day_before_holiday"] = g["holiday"].shift(-1).fillna(False).astype(bool)
    df["day_after_holiday"] = g["holiday"].shift(1).fillna(False).astype(bool)
    df["day_before_closed"] = g["shops_closed"].shift(-1).fillna(False).astype(bool)
    return df


HOLIDAY_NAMES = {
    "Den vzniku samostatneho ceskoslovenskeho statu": "Czechoslovak Independence Day",
    "Den osvobozeni": "Liberation Day",
    "Den ceske statnosti": "Czech Statehood Day",
    "Cyrila a Metodej": "Cyril and Methodius Day",
    "Jan Hus": "Jan Hus Day",
    "New Years Day": "New Year's Day",
}


@figure("holiday-effects")
def holiday_effects(th: Theme, d: Data) -> None:
    df = _ratio_frame(d)
    kinds = [
        ("Public holiday", "holiday"),
        ("Shops closed", "shops_closed"),
        ("Day before a holiday", "day_before_holiday"),
        ("Day after a holiday", "day_after_holiday"),
        ("Day before shops close", "day_before_closed"),
        ("School holidays", "school_holidays"),
        ("Blackout (train only)", "blackout"),
    ]
    rows = []
    for label, col in kinds:
        m = df[col].fillna(False).astype(bool)
        rows.append((label, df.loc[m, "ratio"].mean(), int(m.sum())))
    named = df[df["holiday_name"].notna()].groupby("holiday_name")["ratio"].agg(["mean", "count"])
    named = named[named["count"] >= 8].sort_values("mean")
    show = pd.concat([named.head(7), named.tail(4)])
    fig, (ax1, ax2) = make_fig(4.0, ncols=2, gridspec_kw={"width_ratios": [1, 1.15]})
    for ax, labels, vals, ns, title in (
        (ax1, [r[0] for r in rows], [r[1] for r in rows], [r[2] for r in rows], "By day type"),
        (
            ax2,
            [HOLIDAY_NAMES.get(n, n) for n in show.index],
            list(show["mean"]),
            list(show["count"]),
            "By named holiday",
        ),
    ):
        style_ax(ax, th, grid="x")
        y = np.arange(len(labels))[::-1]
        cols = [th.primary if v < 1 else th.teal for v in vals]
        ax.barh(y, [v - 1 for v in vals], left=1, color=cols, height=0.62)
        ax.axvline(1, color=th.ink, linewidth=0.9)
        ax.set_yticks(y, labels)
        for yy, v, n in zip(y, vals, ns, strict=True):
            ax.text(
                max(v, 1) + 0.012, yy, f"{v:.2f}  (n={n})", va="center", ha="left", fontsize=7.5,
                color=th.muted,
            )  # fmt: skip
        ax.set_xlim(min(min(vals) - 0.06, 0.7), max(max(vals) + 0.32, 1.3))
        ax.set_title(title, pad=8)
        ax.set_xlabel("Orders / centred 28-day median")
    finish(
        fig, th, "holiday-effects", "Holiday and event effects",
        "Orders divided by a centred 28-day rolling median, averaged over warehouses and years "
        "(named holidays with at least 8 observations)",
        "Source: core.daily_orders, core.calendar",
    )  # fmt: skip


@figure("christmas-runup")
def christmas_runup(th: Theme, d: Data) -> None:
    df = _ratio_frame(d)
    cz = df[df["warehouse"].isin(["Prague_1", "Prague_2", "Prague_3", "Brno_1"])]
    fig, ax = make_fig(3.6)
    style_ax(ax, th)
    for yr, c in zip([2021, 2022, 2023], [th.slate, th.blue, th.primary], strict=True):
        xm = pd.Timestamp(f"{yr}-12-25")
        sub = cz[
            (cz["date"] >= xm - pd.Timedelta(days=16)) & (cz["date"] <= xm + pd.Timedelta(days=9))
        ]
        s = sub.assign(rel=(sub["date"] - xm).dt.days).groupby("rel")["ratio"].mean()
        ax.plot(s.index, s.values, color=c, label=f"Christmas {yr}", linewidth=1.6, marker="o",
                markersize=2.6)  # fmt: skip
    ax.axhline(1, color=th.line, linewidth=0.9)
    ax.axvline(0, color=th.amber, linestyle=(0, (3, 3)), linewidth=0.9)
    ax.text(0.3, ax.get_ylim()[1] * 0.99, "25 Dec", color=th.amber, fontsize=7.5, va="top")
    ax.set_xlabel("Days relative to 25 December")
    ax.set_ylabel("Orders / 28-day median")
    ax.set_xlim(-16, 9)
    legend_tl(ax, th, ncol=3)
    finish(
        fig, th, "christmas-runup", "The Christmas run-up",
        "Prague_1/2/3 and Brno_1: the rush peaks on 22-23 December, then collapses",
        "Source: core.daily_orders, core.calendar",
    )  # fmt: skip


# --------------------------------------------------------------------------- 4. backtest design
@figure("origin-timeline")
def origin_timeline(th: Theme, d: Data) -> None:
    og = d.origins.sort_values("origin").reset_index(drop=True)
    first = d.orders["date"].min()
    last = d.orders["date"].max()
    fig, ax = make_fig(5.0)
    style_ax(ax, th, grid="x")
    n = len(og)
    for i, r in og.iterrows():
        y = n - int(i)  # type: ignore[call-overload]
        o = r["origin"]
        end = o + pd.Timedelta(days=61)
        c = th.primary if r["split"] == "confirm" else th.blue
        ax.barh(y, (o - first).days, left=first, height=0.46, color=th.line, linewidth=0)
        ax.barh(y, 61, left=o, height=0.46, color=c, linewidth=0)
        ax.plot([o, o], [y - 0.34, y + 0.34], color=th.ink, linewidth=1.2)
        ax.text(end + pd.Timedelta(days=12), y, f"{o:%Y-%m-%d}", va="center", fontsize=7.5,
                color=th.muted)  # fmt: skip
    final_start = last + pd.Timedelta(days=1)
    ax.barh(0, (last - first).days, left=first, height=0.46, color=th.line, linewidth=0)
    ax.barh(0, 61, left=final_start, height=0.46, color="none", edgecolor=th.primary,
            hatch="////", linewidth=0.9)  # fmt: skip
    ax.plot([last, last], [-0.34, 0.34], color=th.ink, linewidth=1.2)
    ax.text(final_start + pd.Timedelta(days=75), 0, "final forecast", va="center", fontsize=7.5,
            color=th.muted)  # fmt: skip
    ax.set_yticks(range(n, -1, -1), [f"Origin {i + 1}" for i in range(n)] + ["Final"])
    ax.set_ylim(-0.7, n + 0.7)
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.set_xlim(first, pd.Timestamp("2024-12-15"))
    handles = [
        Patch(color=th.line, label="History the model sees"),
        Patch(color=th.blue, label="Tuning window (61 days)"),
        Patch(color=th.primary, label="Confirm window (held back)"),
        Patch(facecolor="none", edgecolor=th.primary, hatch="////", label="Kaggle test period"),
        Line2D([], [], color=th.ink, linewidth=1.2, label="Origin (last observed day)"),
    ]
    ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=5,
              borderaxespad=0.2, handlelength=1.3, columnspacing=1.2)  # fmt: skip
    finish(
        fig, th, "origin-timeline", "Rolling-origin backtest design",
        "Ten origins: 7 for every development decision, 3 held back to confirm. The Kaggle test "
        "period is forecast once, at the end",
        "Source: forecast.backtest_prediction (origins), core.daily_orders (history)",
    )  # fmt: skip


# --------------------------------------------------------------------------- 5. leaderboard
def _wmape_pair(d: Data, label: str) -> tuple[float, float, float, float]:
    t, c = d.run(label, "tuning"), d.run(label, "confirm")
    return t["wmape_mean"], t["wmape_std"], c["wmape_mean"], c["wmape_std"]


def _paired_bars(
    ax: plt.Axes,
    th: Theme,
    d: Data,
    rows: list[tuple[str, str]],
    highlight: str | None = None,
    inline: bool = False,
) -> None:
    """Tuning and confirm WMAPE per setup; exact values sit in two columns right of the axes."""
    style_ax(ax, th, grid="x")
    y = np.arange(len(rows))[::-1].astype(float)
    h = 0.34
    for yy, (_, key) in zip(y, rows, strict=True):
        tm, ts, cm, cs = _wmape_pair(d, key)
        sel = key == highlight
        ax.barh(yy + h / 2, tm, height=h, color=th.soft, linewidth=0)
        ax.barh(yy - h / 2, cm, height=h, color=th.primary, linewidth=0)
        ax.errorbar([tm, cm], [yy + h / 2, yy - h / 2], xerr=[ts, cs], fmt="none",
                    ecolor=th.ink, elinewidth=0.9, capsize=2, alpha=0.85)  # fmt: skip
        if inline:
            for yo, val, std, c in ((h / 2, tm, ts, th.muted), (-h / 2, cm, cs, th.ink)):
                ax.text(val + std + 0.0012, yy + yo, f"{val * 100:.2f}%", va="center", ha="left",
                        fontsize=7.4, color=c)  # fmt: skip
            continue
        for col_x, val, std, c, weight in (
            (1.02, tm, ts, th.muted, "normal"),
            (1.2, cm, cs, th.ink, "semibold" if sel else "normal"),
        ):
            ax.annotate(
                f"{val * 100:.2f}% ± {std * 100:.2f}", (col_x, yy), xycoords=("axes fraction", "data"),
                va="center", ha="left", fontsize=7.6, color=c, fontweight=weight,
                annotation_clip=False,
            )  # fmt: skip
    if not inline:
        for col_x, lab, c in ((1.02, "Tuning", th.muted), (1.2, "Confirm", th.primary)):
            ax.annotate(lab, (col_x, len(rows) - 0.3), xycoords=("axes fraction", "data"),
                        fontsize=7.6, color=c, fontweight="semibold", annotation_clip=False)  # fmt: skip
    ax.set_yticks(y, [r[0] for r in rows])
    ax.set_ylim(-0.6, len(rows) + 0.05)
    pct_axis(ax, "x")
    ax.set_xlabel("WMAPE, mean over origins (whiskers: ± 1 std across origins)")


@figure("model-leaderboard")
def model_leaderboard(th: Theme, d: Data) -> None:
    rows = [
        ("Final ensemble (Round 5)", FINAL),
        ("Round 4 ensemble: LGB-t + XGB-t + TFT", R4_FINAL),
        ("LightGBM, tuned", LGB_TUNED),
        ("XGBoost, tuned", XGB_TUNED),
        ("LightGBM", LGB),
        ("XGBoost", XGB),
        ("TFT", TFT),
        ("AutoARIMA + regressors", ARIMA),
        ("Prophet", PROPHET),
    ]
    rows.sort(key=lambda r: d.run(r[1], "tuning")["wmape_mean"])
    fig, ax = make_fig(4.9)
    _paired_bars(ax, th, d, rows, highlight=FINAL)
    ax.axvline(NAIVE_WMAPE, color=th.amber, linestyle=(0, (4, 3)), linewidth=1.0)
    ax.set_xlim(0, 0.125)
    ax.legend(handles=[Patch(color=th.soft, label="Tuning origins (7)"),
                       Patch(color=th.primary, label="Confirm origins (3, held back)"),
                       Line2D([], [], color=th.amber, linestyle=(0, (4, 3)),
                              label="Naive 7.1% (same weekday)")],
              loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3, borderaxespad=0.2,
              columnspacing=1.2)  # fmt: skip
    finish(
        fig, th, "model-leaderboard", "Model families on the rolling-origin backtests",
        "Global gradient-boosted trees win; the ensemble is the most stable on held-back origins",
        "Source: forecast.backtest_run; naive reference from the evaluation notes",
    )  # fmt: skip


# --------------------------------------------------------------------------- 6. ablations
ABLATION_NAMES = {
    "stride_7": "Sub-origins every 7 days (vs 3)",
    "level_window_28": "28-day level anchor (vs 14)",
    "l1_level_weighted": "L1 loss weighted by level",
    "l2_level_weighted": "L2 loss weighted by level",
    "target_raw": "Raw target (orders, not ratio)",
    "target_log_ratio": "Log-ratio target",
    "target_log": "Log target",
    "huber": "Huber loss",
    "no_static": "Without warehouse / country",
    "no_user_activity": "Without user-activity features",
    "no_history": "Without history features",
    "recency_hl365": "Recency weights (365-day half-life)",
    "window_730d": "Two-year training window",
    "keep_disrupted": "Keep disrupted days in training",
    "stride_1": "Sub-origins every day",
    "no_yoy": "Without year-on-year features",
    "no_holiday": "Without holiday features",
}


@figure("ablations")
def ablations(th: Theme, d: Data) -> None:
    runs = d.runs
    r2 = runs[(runs["round"] == "r2_ablations") & (runs["split"] == "tuning")]
    ref = float(r2[r2["setup"] == "ref"]["wmape_mean"].iloc[0])
    r2 = r2[r2["setup"] != "ref"].assign(delta=lambda x: (x["wmape_mean"] - ref) * 100)
    r2 = r2.sort_values("delta", ascending=False)
    conf = runs[(runs["round"] == "r2_ablations") & (runs["split"] == "confirm")]
    confirm = {r["setup"]: r["wmape_mean"] for _, r in conf.iterrows()}
    fig, ax = make_fig(5.3)
    style_ax(ax, th, grid="x")
    y = np.arange(len(r2))
    cols = [th.teal if v < 0 else th.primary for v in r2["delta"]]
    ax.barh(y, r2["delta"], color=cols, height=0.62, linewidth=0)
    ax.axvline(0, color=th.ink, linewidth=0.9)
    ax.set_yticks(y, [ABLATION_NAMES.get(s, s) for s in r2["setup"]])
    for yy, (_, r) in zip(y, r2.iterrows(), strict=True):
        v = r["delta"]
        extra = ""
        if r["setup"] in confirm:
            extra = f"   confirm {confirm[r['setup']] * 100:.2f}% (ref {confirm['ref'] * 100:.2f}%)"
        ax.text(v + (0.012 if v >= 0 else -0.012), yy, f"{v:+.2f}{extra}", va="center",
                ha="left" if v >= 0 else "right", fontsize=7.5,
                color=th.ink if extra else th.muted)  # fmt: skip
    ax.set_xlim(-1.25, 1.45)
    ax.set_xlabel(f"Change in tuning WMAPE, percentage points (reference: {ref * 100:.2f}%)")
    ax.legend(handles=[Patch(color=th.teal, label="Better than the reference"),
                       Patch(color=th.primary, label="Worse than the reference")],
              loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, borderaxespad=0.2)  # fmt: skip
    finish(
        fig, th, "ablations", "Round 2: ablations of the LightGBM reference",
        "One change at a time on the 7 tuning origins; only the two flagged rows were also "
        "scored on the confirm origins",
        "Source: forecast.backtest_run (round r2_ablations)",
    )  # fmt: skip


# --------------------------------------------------------------------------- 7. transfer
@figure("tuning-transfer")
def tuning_transfer(th: Theme, d: Data) -> None:
    r1_to_r4 = d.runs[~d.runs["round"].str.startswith("r5")]
    both = r1_to_r4.pivot_table(index="label", columns="split", values="wmape_mean").dropna()
    ref_t, ref_c = both.loc[LGB, "tuning"], both.loc[LGB, "confirm"]
    families = d.runs.drop_duplicates("label").set_index("label")["model_type"]
    fam_color = {
        "lightgbm": th.blue, "xgboost": th.teal, "tft": th.purple,
        "arima": th.history, "prophet": th.green, "ensemble": th.primary,
    }  # fmt: skip
    names = {
        "r2_ablations:stride_7": "stride 7", "r2_ablations:target_raw": "raw target",
        "r2b_combinations:combo_l1": "combo L1", "r2b_combinations:combo_raw": "combo raw",
        LGB_TUNED: "LGB tuned", XGB_TUNED: "XGB tuned", XGB: "XGB",
        TFT: "TFT", R4_FINAL: "R4 ensemble",
        "r4_ensembles:ens_defaults_tuned_tft_mean": "5 GBMs + TFT",
        "r4_ensembles:ens_gbm_tuned_mean": "LGB-t + XGB-t",
    }  # fmt: skip
    fig, (ax1, ax2) = make_fig(4.7, ncols=2, gridspec_kw={"width_ratios": [1.35, 1]})
    style_ax(ax1, th, grid="both")
    for label, r in both.iterrows():
        if label in (LGB, "r2_ablations:ref"):
            continue
        dx, dy = (r["tuning"] - ref_t) * 100, (r["confirm"] - ref_c) * 100
        ax1.scatter(dx, dy, s=34, color=fam_color[str(families[label])], zorder=3, linewidth=0)
        if label in names:
            off = {"XGB tuned": (-5, 4), "LGB tuned": (6, 4), "stride 7": (-5, 3),
                   "R4 ensemble": (-6, -10), "LGB-t + XGB-t": (-5, 4),
                   "5 GBMs + TFT": (6, -3), "TFT": (-7, -3)}.get(names[label], (5, 4))  # fmt: skip
            ax1.annotate(names[label], (dx, dy), xytext=off, textcoords="offset points",
                         fontsize=7.2, color=th.ink,
                         ha="right" if off[0] < 0 else "left")  # fmt: skip
    ax1.axhline(0, color=th.ink, linewidth=0.8)
    ax1.axvline(0, color=th.ink, linewidth=0.8)
    ax1.scatter([0], [0], s=60, facecolor="none", edgecolor=th.ink, zorder=4)
    ax1.annotate("default LightGBM", (0, 0), xytext=(6, -11), textcoords="offset points",
                 fontsize=7.2, color=th.muted)  # fmt: skip
    ax1.set_xlim(-0.85, 0.75)
    ax1.set_ylim(-0.45, 1.6)
    ax1.text(0.74, 1.57, "off scale: raw target (+3.9 pp), combo raw (+3.1),\nARIMA, Prophet (> +2.5 on tuning)",
             fontsize=6.8, color=th.muted, ha="right", va="top")  # fmt: skip
    ax1.set_xlabel("Change in tuning WMAPE vs default LightGBM (pp)")
    ax1.set_ylabel("Change in confirm WMAPE (pp)")
    ax1.set_title("Gains on tuning origins rarely carry over", pad=8)
    ax1.text(-0.82, -0.40, "better on both", fontsize=7.2, color=th.teal, va="bottom")
    ax1.text(-0.82, 1.55, "better on tuning,\nworse on confirm", fontsize=7.2, color=th.primary,
             va="top")  # fmt: skip
    rows = [("LightGBM", LGB), ("LightGBM, tuned", LGB_TUNED), ("XGBoost", XGB),
            ("XGBoost, tuned", XGB_TUNED)]  # fmt: skip
    _paired_bars(ax2, th, d, rows, inline=True)
    ax2.set_xlim(0, 0.085)
    ax2.set_xlabel("WMAPE (whiskers: ± 1 std)")
    ax1.set_xlabel("Change in tuning WMAPE vs default LightGBM (pp)")
    ax2.set_title("Tuning helped, confirm did not follow", pad=8)
    finish(
        fig, th, "tuning-transfer", "Did the tuning gains transfer?",
        "Optuna lowered tuning WMAPE by 0.4 pp, but the held-back origins show no gain",
        "Source: forecast.backtest_run (all setups scored on both splits)",
    )  # fmt: skip


# --------------------------------------------------------------------------- 8. ensembles
@figure("ensembles")
def ensembles(th: Theme, d: Data) -> None:
    rows = [
        ("LGB-tuned + XGB-tuned + TFT · equal", R4_FINAL),
        ("same three · optimised weights", "r4_ensembles:ens_gbm_tft_opt"),
        ("LGB-tuned + XGB-tuned · equal", "r4_ensembles:ens_gbm_tuned_mean"),
        ("5 GBMs (default + tuned) + TFT · equal", "r4_ensembles:ens_defaults_tuned_tft_mean"),
        ("all 7 setups · optimised weights", "r4_ensembles:ens_all_opt"),
        ("Best single model: LightGBM", LGB),
    ]
    fig, ax = make_fig(3.9)
    _paired_bars(ax, th, d, rows, highlight=R4_FINAL)
    ax.set_xlim(0, 0.095)
    ax.legend(handles=[Patch(color=th.soft, label="Tuning origins (leave-one-origin-out)"),
                       Patch(color=th.primary, label="Confirm origins")],
              loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, borderaxespad=0.2)  # fmt: skip
    finish(
        fig, th, "ensembles", "Round 4: ensembles",
        "Equal weights beat optimised weights; mixing tree models with the TFT cuts the spread "
        "across origins",
        "Source: forecast.backtest_run (round r4_ensembles)",
    )  # fmt: skip


# --------------------------------------------------------------------------- R5. seed noise
SEED_ROWS = [
    ("LightGBM tuned (reference)", "r5_preholiday:lgbm_ref", "r5_seeds:lgbm_ref_s", "lightgbm"),
    ("+ last-year holiday effect", "r5_preholiday:lgbm_event", "r5_seeds:lgbm_event_s", "lightgbm"),
    ("+ next-holiday descriptors", "r5_preholiday:lgbm_ahead", "r5_seeds:lgbm_ahead_s", "lightgbm"),
    ("XGBoost tuned (reference)", "r5_preholiday:xgb_ref", "r5_seeds:xgb_ref_s", "xgboost"),
    ("+ next-holiday descriptors", "r5_preholiday:xgb_ahead", "r5_seeds:xgb_ahead_s", "xgboost"),
]


@figure("seed-noise")
def seed_noise(th: Theme, d: Data) -> None:
    fig, ax = make_fig(3.6)
    style_ax(ax, th, grid="x")
    y = np.arange(len(SEED_ROWS))[::-1].astype(float)
    fam = {"lightgbm": th.blue, "xgboost": th.teal}
    for yy, (_, first, stem, family) in zip(y, SEED_ROWS, strict=True):
        vals = [d.run(first, "tuning")["wmape_mean"]]
        vals += [d.run(f"{stem}{k}", "tuning")["wmape_mean"] for k in (1, 2, 3)]
        vals = np.array(vals) * 100
        ax.hlines(yy, vals.min(), vals.max(), color=th.line, linewidth=6, zorder=1)
        ax.scatter(vals[1:], [yy] * 3, s=26, color=fam[family], alpha=0.55, zorder=3, linewidth=0)
        ax.scatter([vals[0]], [yy], s=40, facecolor="none", edgecolor=fam[family], zorder=4,
                   linewidth=1.3)  # fmt: skip
        ax.plot([vals.mean()] * 2, [yy - 0.28, yy + 0.28], color=th.ink, linewidth=1.6, zorder=5)
        ax.text(vals.max() + 0.03, yy, f"mean {vals.mean():.2f}%   range {np.ptp(vals):.2f} pp",
                va="center", fontsize=7.4, color=th.muted)  # fmt: skip
    ax.set_yticks(y, [r[0] for r in SEED_ROWS])
    ax.set_xlim(5.2, 5.95)
    ax.set_xlabel("Tuning WMAPE (%) with four random seeds; open circle = seed 42, bar = mean")
    ax.legend(handles=[Patch(color=th.blue, label="LightGBM"), Patch(color=th.teal, label="XGBoost")],
              loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, borderaxespad=0.2)  # fmt: skip
    finish(
        fig, th, "seed-noise", "Round 5: how much does the random seed move the score?",
        "Up to 0.3 pp with identical settings, as large as most feature effects; averaged over "
        "seeds the pre-holiday features gain only about 0.04 pp",
        "Source: forecast.backtest_run (rounds r5_preholiday, r5_seeds)",
    )  # fmt: skip


# --------------------------------------------------------------------------- R5. young warehouses
_REF_SEEDS = {"lgbm": ("r5_preholiday:lgbm_ref", "r5_seeds:lgbm_ref_s1"),
              "xgb": ("r5_preholiday:xgb_ref", "r5_seeds:xgb_ref_s1")}  # fmt: skip
YOUNG_ROWS = [
    ("lgbm", "Reference (tuned)", None),
    ("lgbm", "+ warehouse age", "r5_young_ablation:lgbm_age_only"),
    ("lgbm", "+ 91-day trend", "r5_young_ablation:lgbm_trend_only"),
    ("lgbm", "+ age and trend", "r5_young:lgbm_young_feats"),
    ("lgbm", "+ age, trend, young recency 180 d", "r5_young:lgbm_young_feats_recency180"),
    ("lgbm", "young recency 365 d only", "r5_young:lgbm_young_recency365"),
    ("lgbm", "separate young-warehouse model", "r5_young:lgbm_young_separate"),
    ("xgb", "Reference (tuned)", None),
    ("xgb", "+ warehouse age", "r5_young_ablation:xgb_age_only"),
    ("xgb", "+ 91-day trend", "r5_young_ablation:xgb_trend_only"),
    ("xgb", "+ age and trend", "r5_young:xgb_young_feats"),
    ("xgb", "young recency 180 d only", "r5_young:xgb_young_recency180"),
    ("xgb", "separate young-warehouse model", "r5_young:xgb_young_separate"),
]
YOUNG_PICKS = {"r5_young_ablation:lgbm_trend_only", "r5_young:xgb_young_feats"}


@figure("young-features")
def young_features(th: Theme, d: Data) -> None:
    fig, ax = make_fig(4.9)
    style_ax(ax, th, grid="x")
    fam = {"lgbm": th.blue, "xgb": th.teal}
    y = np.arange(len(YOUNG_ROWS))[::-1].astype(float)
    refs = {}
    for yy, (family, _name, stem) in zip(y, YOUNG_ROWS, strict=True):
        labels = _REF_SEEDS[family] if stem is None else (f"{stem}_s42", f"{stem}_s1")
        vals = np.array([d.run(lab, "tuning")["wmape_mean"] for lab in labels]) * 100
        mean = float(vals.mean())
        if stem is None:
            refs[family] = mean
        pick = stem in YOUNG_PICKS
        ax.hlines(yy, vals.min(), vals.max(), color=th.line, linewidth=5, zorder=1)
        ax.scatter(vals, [yy] * 2, s=22, color=fam[family], alpha=0.6, zorder=3, linewidth=0)
        ax.plot([mean] * 2, [yy - 0.3, yy + 0.3], color=th.primary if pick else th.ink,
                linewidth=2.0 if pick else 1.4, zorder=5)  # fmt: skip
        delta = "" if stem is None else f"  ({mean - refs[family]:+.2f} pp)"
        ax.annotate(f"{mean:.2f}%{delta}", (1.01, yy), xycoords=("axes fraction", "data"),
                    va="center", ha="left", fontsize=7.4, color=th.primary if pick else th.muted,
                    fontweight="semibold" if pick else "normal",
                    annotation_clip=False)  # fmt: skip
    for family, x in refs.items():
        rows = [yy for yy, r in zip(y, YOUNG_ROWS, strict=True) if r[0] == family]
        ax.vlines(x, min(rows) - 0.45, max(rows) + 0.45, color=fam[family], linestyle=(0, (3, 3)),
                  linewidth=0.9, zorder=0)  # fmt: skip
    ax.axhline(y[6] - 0.5, color=th.line, linewidth=0.8)
    ax.set_yticks(y, [r[1] for r in YOUNG_ROWS])
    ax.set_xlim(4.95, 5.8)
    ax.set_xlabel("Tuning WMAPE (%), seeds 42 and 1; bar = mean, dashed = reference mean")
    ax.legend(handles=[Patch(color=th.blue, label="LightGBM"), Patch(color=th.teal, label="XGBoost"),
                       Line2D([], [], color=th.primary, linewidth=2, label="Kept for Round 5")],
              loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3, borderaxespad=0.2)  # fmt: skip
    finish(
        fig, th, "young-features", "Round 5: features for young warehouses",
        "A 91-day trend and the warehouse age help; shorter recency for young warehouses and a "
        "separate model do not",
        "Source: forecast.backtest_run (rounds r5_young, r5_young_ablation)",
    )  # fmt: skip


# --------------------------------------------------------------------------- R5. ensembles
@figure("round5-ensembles")
def round5_ensembles(th: Theme, d: Data) -> None:
    rows = [
        ("Final: R5 GBMs + both TFTs", FINAL),
        ("R5 GBMs + holiday-aware TFT", "r5_ensembles:r5_gbm_tft5"),
        ("R5 GBMs + Round 1 TFT", "r5_ensembles:r5_gbm_tft1"),
        ("R4 GBMs + holiday-aware TFT", "r5_ensembles:r4_gbm_tft5"),
        ("R5 members · optimised weights", "r5_ensembles:r5_all_opt"),
        ("R5 GBMs only", "r5_ensembles:r5_gbm"),
        ("Round 4 final ensemble", R4_FINAL),
    ]
    fig, ax = make_fig(4.3)
    _paired_bars(ax, th, d, rows, highlight=FINAL)
    ax.set_xlim(0, 0.075)
    ax.legend(handles=[Patch(color=th.soft, label="Tuning origins (leave-one-origin-out)"),
                       Patch(color=th.primary, label="Confirm origins")],
              loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, borderaxespad=0.2)  # fmt: skip
    finish(
        fig, th, "round5-ensembles", "Round 5: ensembles of the improved members",
        "Each family weighted 1/3 and split equally across its runs; tuning WMAPE falls from "
        "5.30% to 4.90%",
        "Source: forecast.backtest_run (rounds r4_ensembles, r5_ensembles)",
    )  # fmt: skip


# --------------------------------------------------------------------------- 9. final errors
@figure("final-errors")
def final_errors(th: Theme, d: Data) -> None:
    def get(split: str, br: str) -> pd.DataFrame:
        return d.metric(FINAL, split, br).set_index("key")

    fig, axes = make_fig(6.4, nrows=2, ncols=2, gridspec_kw={"width_ratios": [1.15, 1]})
    panels = [
        (axes[0][0], "warehouse", "By warehouse", d.order_wh),
        (
            axes[0][1],
            "day_type",
            "By day type",
            ["regular", "holiday", "pre_holiday", "post_holiday"],
        ),
        (axes[1][0], "horizon_week", "By horizon week", [str(i) for i in range(1, 10)]),
        (axes[1][1], "origin", "By origin", None),
    ]
    for ax, br, title, order in panels:
        style_ax(ax, th)
        tun, con = get("tuning", br), get("confirm", br)
        if order is None:
            allm = pd.concat([tun, con])
            keys = sorted(allm.index)
            cols = [th.primary if k in con.index else th.soft for k in keys]
            ax.bar(
                range(len(keys)),
                [float(allm.loc[k, "wmape"]) for k in keys],
                color=cols,
                width=0.66,
            )
            ax.plot(range(len(keys)), [float(allm.loc[k, "bias"]) for k in keys], linestyle="none",
                    marker="D", markersize=3.4, color=th.ink, zorder=4)  # fmt: skip
            ax.set_xticks(range(len(keys)), [k[2:7] for k in keys], fontsize=7)
        else:
            x = np.arange(len(order))
            w = 0.38
            tv = [float(tun["wmape"].get(k, np.nan)) for k in order]
            cv = [float(con["wmape"].get(k, np.nan)) for k in order]
            ax.bar(x - w / 2, tv, width=w, color=th.soft, label="Tuning")
            ax.bar(x + w / 2, cv, width=w, color=th.primary, label="Confirm")
            cb = [float(con["bias"].get(k, np.nan)) for k in order]
            ax.plot(x + w / 2, cb, linestyle="none", marker="D", markersize=3.4, color=th.ink,
                    zorder=4)  # fmt: skip
            rot = 28 if br == "warehouse" else 0
            ax.set_xticks(x, [k.replace("_", "-") if br != "warehouse" else k for k in order], rotation=rot,
                          ha="right" if rot else "center", fontsize=7.2)  # fmt: skip
        ax.axhline(0, color=th.ink, linewidth=0.8)
        pct_axis(ax)
        ax.set_title(title, pad=8)
    axes[0][0].legend(
        handles=[Patch(color=th.soft, label="Tuning"), Patch(color=th.primary, label="Confirm"),
                 Line2D([], [], marker="D", linestyle="none", color=th.ink, markersize=3.4,
                        label="Confirm bias")],
        loc="upper left", ncol=3, fontsize=7.5)  # fmt: skip
    finish(
        fig, th, "final-errors", "Where the final ensemble errs",
        "WMAPE bars and bias diamonds; pre-holiday days and Munich_1 are the weak spots",
        f"Source: forecast.backtest_metric ({FINAL})",
    )  # fmt: skip


# --------------------------------------------------------------------------- 10. backtest windows
WINDOW_MODELS = [
    (FINAL, "Final ensemble", "primary", 1.8),
    (LGB_TUNED, "LightGBM, tuned", "blue", 1.1),
    (TFT, "TFT", "teal", 1.1),
    (PROPHET, "Prophet", "purple", 1.1),
]


def _plot_window(
    ax: plt.Axes, th: Theme, d: Data, wh: str, origin: str, split: str, title: str
) -> None:
    style_ax(ax, th)
    s = d.series([m[0] for m in WINDOW_MODELS], origin, wh, split)
    act = s.drop_duplicates("date").set_index("date")["y"]
    holiday_lines(ax, th, d.holiday_dates(act.index.min(), act.index.max(), wh))
    for label, name, col, lw in WINDOW_MODELS:
        sub = s[s["setup"] == label].set_index("date")["yhat"]
        ax.plot(sub.index, sub.values, color=getattr(th, col), linewidth=lw, label=name,
                zorder=3 if lw > 1.5 else 2)  # fmt: skip
    ax.plot(act.index, act.values, color=th.ink, linewidth=1.2, label="Actual", zorder=4)
    f = s[s["setup"] == FINAL]
    wm = (f["yhat"] - f["y"]).abs().sum() / f["y"].sum()
    ax.set_title(f"{title}   ·   ensemble WMAPE {wm * 100:.1f}%", pad=8, fontsize=8.8)
    thousands_axis(ax)
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))


@figure("backtest-windows")
def backtest_windows(th: Theme, d: Data) -> None:
    fig, axes = make_fig(6.4, nrows=2, ncols=2)
    cases = [
        (axes[0][0], "Prague_1", "2023-11-15", "confirm", "Prague_1 · Christmas 2023"),
        (axes[0][1], "Budapest_1", "2023-03-15", "confirm", "Budapest_1 · Easter 2023"),
        (axes[1][0], "Munich_1", "2024-01-14", "confirm", "Munich_1 · fast ramp-up, Jan-Mar 2024"),
        (axes[1][1], "Brno_1", "2022-09-15", "tuning", "Brno_1 · autumn 2022 slowdown"),
    ]
    for ax, wh, origin, split, title in cases:
        _plot_window(ax, th, d, wh, origin, split, title)
    handles, labels = axes[0][0].get_legend_handles_labels()
    handles.append(holiday_handle(th))
    labels.append("Holiday")
    fig.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.01, 0.915), ncol=6,
               frameon=False, fontsize=8, handlelength=1.6)  # fmt: skip
    finish(
        fig, th, "backtest-windows", "Forecast vs actual in four backtest windows",
        "Orders per day over the 61 days after the origin; the ensemble tracks the weekly "
        "pattern and the holidays",
        "Source: forecast.backtest_prediction", header_in=0.95,
    )  # fmt: skip


# --------------------------------------------------------------------------- 11. importance
FAMILIES = {
    "calendar": ["month", "dow", "week_of_year", "dom", "days_to_month_end", "year_sin1",
                 "year_cos1", "year_sin2", "year_cos2", "year_sin3", "year_cos3"],
    "holiday": ["holiday", "shops_closed", "school_holidays", "winter_school_holidays",
                "holiday_group", "days_to_next_off", "days_since_prev_off", "off_next1",
                "off_next3", "off_prev1", "off_prev3", "days_from_easter", "days_from_xmas_eve"],
    "history": ["lvl7_ratio", "lvl28_ratio", "lvl91_ratio", "cv28", "trend28", "last_ratio",
                "sdow4_ratio", "sdow8_ratio", "origin_dow"],
    "year-on-year": ["yoy_ratio", "yoy_ratio_smooth", "yoy2_ratio", "yoy_growth"],
    "user activity": ["ua1_momentum", "ua2_momentum", "ua2_per_order"],
    "static": ["warehouse", "country"],
    "horizon": ["horizon"],
}  # fmt: skip
FEATURE_FAMILY = {f: fam for fam, fs in FAMILIES.items() for f in fs}


@figure("feature-importance")
def feature_importance(th: Theme, d: Data) -> None:
    imp = repo.feature_importance(d.engine, LGB_TUNED, top=60)
    imp["family"] = imp["feature"].map(FEATURE_FAMILY)
    assert imp["family"].notna().all(), imp[imp["family"].isna()]
    fam_color = {
        "calendar": th.blue, "holiday": th.amber, "history": th.slate, "year-on-year": th.teal,
        "user activity": th.purple, "static": th.green, "horizon": th.primary,
    }  # fmt: skip
    total = imp["importance"].sum()
    top = imp.head(20).iloc[::-1]
    fig, (ax1, ax2) = make_fig(5.0, ncols=2, gridspec_kw={"width_ratios": [1.6, 1]})
    style_ax(ax1, th, grid="x")
    ax1.barh(top["feature"], top["importance"] / total, color=[fam_color[f] for f in top["family"]],
             height=0.66)  # fmt: skip
    pct_axis(ax1, "x")
    ax1.set_xlabel("Share of total gain")
    ax1.set_title("Top 20 features", pad=8)
    ax1.legend(handles=[Patch(color=c, label=k) for k, c in fam_color.items()], loc="lower right",
               fontsize=7.5)  # fmt: skip
    fam = imp.groupby("family")["importance"].sum().div(total).sort_values()
    style_ax(ax2, th, grid="x")
    ax2.barh(fam.index, fam.values, color=[fam_color[f] for f in fam.index], height=0.6)
    for i, v in enumerate(fam.values):
        ax2.text(v + 0.006, i, f"{v * 100:.0f}%", va="center", fontsize=7.8, color=th.muted)
    pct_axis(ax2, "x")
    ax2.set_xlim(0, fam.max() * 1.2)
    ax2.set_title("By feature family", pad=8)
    ax2.set_xlabel("Share of total gain")
    finish(
        fig, th, "feature-importance", "What the tuned LightGBM uses",
        "Gain importance of the tuned model on the tuning origins",
        "Source: forecast.feature_importance (r3_tuned_lightgbm:lightgbm_tuned)",
    )  # fmt: skip


# --------------------------------------------------------------------------- 11b. SHAP
SHAP_DAYS = [("Prague_1", "2024-04-01"), ("Brno_1", "2024-05-08")]


def _waterfall(ax: object, th: Theme, steps: list[dict[str, object]], title: str) -> None:
    """Horizontal waterfall: totals from the axis floor in slate, steps red (up) or blue (down)."""
    vals = [float(s["orders"]) for s in steps]  # type: ignore[arg-type]
    n = len(vals)
    running, points, bars = 0.0, [], []
    for i, v in enumerate(vals):
        if i in (0, n - 1):
            running = v
            bars.append((None, v, th.slate))
            points.append(v)
        else:
            start, running = running, running + v
            bars.append((min(start, running), abs(v), th.primary if v >= 0 else th.blue))
            points += [start, running]
    lo, hi = min(points), max(points)
    floor = max(0.0, lo - (hi - lo) * 0.6)
    style_ax(ax, th, grid="x")  # type: ignore[arg-type]
    for i, (left, width, color) in enumerate(bars):
        start = floor if left is None else left
        span = width - floor if left is None else width
        ax.barh(i, span, left=start, color=color, height=0.62)  # type: ignore[attr-defined]
        text = f"{vals[i]:,.0f}" if left is None else f"{vals[i]:+,.0f}".replace("-", "\u2212")
        gap = (hi - floor) * 0.012
        ax.text(start + span + gap, i, text, va="center", fontsize=7.4, color=th.muted)  # type: ignore[attr-defined]
    ax.set_yticks(range(n), [str(s["step"]) for s in steps], fontsize=7.8)  # type: ignore[attr-defined]
    ax.invert_yaxis()  # type: ignore[attr-defined]
    ax.set_xlim(floor, hi + (hi - floor) * 0.16)  # type: ignore[attr-defined]
    thousands_axis(ax, "x")  # type: ignore[arg-type]
    ax.set_title(title, pad=8, fontsize=8.8)  # type: ignore[attr-defined]


@figure("shap-waterfall")
def shap_waterfall(th: Theme, d: Data) -> None:
    fig, axes = make_fig(4.3, ncols=2)
    for ax, (wh, day) in zip(axes, SHAP_DAYS, strict=True):  # type: ignore[call-overload]
        x = repo.forecast_explanation(d.engine, wh, day)
        name = HOLIDAY_NAMES.get(str(x["holiday"]), str(x["holiday"]))
        ts = pd.Timestamp(day)
        _waterfall(ax, th, x["steps"], f"{wh}, {ts:%a} {ts.day} {ts:%b} ({name})")
    fig.legend(
        handles=[Patch(color=th.primary, label="Adds orders"), Patch(color=th.blue,
                 label="Removes orders"), Patch(color=th.slate, label="Total")],
        loc="upper right", ncol=3, fontsize=7.6, frameon=False, bbox_to_anchor=(0.99, 0.905),
    )  # fmt: skip
    finish(
        fig, th, "shap-waterfall", "Why two holidays go opposite ways",
        "SHAP split of the final forecast, in orders; the axis starts above zero",
        "Source: forecast.final_explanation, forecast.final_contribution (final_v2)",
        header_in=0.8,
    )  # fmt: skip


@figure("shap-families")
def shap_families(th: Theme, d: Data) -> None:
    shares = repo.explanation_overview(d.engine)
    pv = shares.pivot(index="family", columns="warehouse", values="share_of_forecast")
    pv = pv.loc[pv.mean(axis=1).sort_values(ascending=False).index, d.order_wh]
    fig, ax = make_fig(3.9)
    cmap = LinearSegmentedColormap.from_list("shap", [th.surface, th.primary])
    vmax = float(pv.to_numpy().max())
    ax.imshow(pv.to_numpy(), cmap=cmap, vmin=0, vmax=vmax, aspect="auto")
    for i in range(pv.shape[0]):
        for j in range(pv.shape[1]):
            v = float(pv.iloc[i, j])
            ax.text(j, i, f"{v * 100:.1f}%", ha="center", va="center", fontsize=7.6,
                    color=th.ink if v < vmax * 0.6 else "#ffffff")  # fmt: skip
    ax.set_xticks(range(pv.shape[1]), list(pv.columns), fontsize=7.8)
    ax.set_yticks(range(pv.shape[0]), list(pv.index), fontsize=7.8)
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    finish(
        fig, th, "shap-families", "What moves each warehouse's daily forecast",
        "Mean absolute daily SHAP effect of each feature family, as a share of the mean daily "
        "forecast (test period)",
        "Source: forecast.final_contribution, forecast.final_explanation (final_v2)",
    )  # fmt: skip


# --------------------------------------------------------------------------- 12. calibration
def _bands_for(fit: pd.DataFrame, test: pd.DataFrame, n: int) -> pd.DataFrame:
    em = ErrorModel.fit(fit)
    fc = test[["warehouse", "date", "horizon", "yhat"]]
    return intervals(em.sample(fc, n, seed=0))


def _loo_bands(d: Data, n: int = 300) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, float]]:
    """Leave-one-origin-out bands on the tuning origins, plus confirm bands from tuning fits."""
    pred = d.tuning_pred.copy()
    pred["date"] = pd.to_datetime(pred["date"])
    pred["origin"] = pd.to_datetime(pred["origin"])
    og = d.origins
    tuning = sorted(og.loc[og["split"] == "tuning", "origin"])
    confirm = sorted(og.loc[og["split"] == "confirm", "origin"])
    cov: dict[str, float] = {}
    bands = []
    for o in tuning:
        test = pred[pred["origin"] == o]
        b = _bands_for(pred[pred["origin"].isin([x for x in tuning if x != o])], test, n)
        cov[f"{o:%Y-%m-%d}"] = coverage(test, b)
        bands.append(b.assign(origin=o))
    fit = pred[pred["origin"].isin(tuning)]
    for o in confirm:
        test = pred[pred["origin"] == o]
        b = _bands_for(fit, test, n)
        cov[f"{o:%Y-%m-%d}"] = coverage(test, b)
        bands.append(b.assign(origin=o))
    return pred, pd.concat(bands), cov


@figure("interval-calibration")
def interval_calibration(th: Theme, d: Data) -> None:
    pred, bands, cov = _loo_bands(d)
    fig = plt.figure(figsize=(9.2, 6.6))
    gs = fig.add_gridspec(2, 2, height_ratios=[1, 1.1])
    ax0 = fig.add_subplot(gs[0, :])
    style_ax(ax0, th)
    confirm_keys = set(
        d.origins.loc[d.origins["split"] == "confirm", "origin"].dt.strftime("%Y-%m-%d")
    )
    order = sorted(cov)
    vals = [cov[k] for k in order]
    ax0.bar(range(len(order)), vals, color=[th.primary if k in confirm_keys else th.soft for k in order],
            width=0.62)  # fmt: skip
    ax0.axhline(0.8, color=th.amber, linestyle=(0, (4, 3)), linewidth=1.1)
    for i, v in enumerate(vals):
        ax0.text(i, v + 0.012, f"{v * 100:.0f}%", ha="center", fontsize=7.8, color=th.ink)
    ax0.set_xticks(range(len(order)), order, fontsize=7.6)
    ax0.set_ylim(0, 1.08)
    pct_axis(ax0)
    ax0.set_title("Coverage of the 80% interval (P10-P90) by held-out origin", pad=22)
    ax0.legend(handles=[Patch(color=th.soft, label="Tuning origin, leave-one-origin-out"),
                        Patch(color=th.primary, label="Confirm origin, error model fitted on tuning"),
                        Line2D([], [], color=th.amber, linestyle=(0, (4, 3)), label="Nominal 80%")],
               loc="lower left", fontsize=7.5, ncol=3, bbox_to_anchor=(0, 1.0))  # fmt: skip
    cases = [
        ("Prague_1", "2022-11-15", "Prague_1 · Christmas 2022 (covered)"),
        ("Prague_1", "2022-09-15", "Prague_1 · autumn 2022 (demand fell below the band)"),
    ]
    for k, (wh, origin, lab) in enumerate(cases):
        ax = fig.add_subplot(gs[1, k])
        style_ax(ax, th)
        o = pd.Timestamp(origin)
        p = pred[(pred["origin"] == o) & (pred["warehouse"] == wh)].sort_values("date")
        b = bands[(bands["origin"] == o) & (bands["warehouse"] == wh)].sort_values("date")
        holiday_lines(ax, th, d.holiday_dates(p["date"].min(), p["date"].max(), wh))
        ax.fill_between(b["date"], b["p10"], b["p90"], color=th.primary, alpha=0.16, linewidth=0,
                        label="P10-P90")  # fmt: skip
        ax.plot(p["date"], p["yhat"], color=th.primary, linewidth=1.4, label="Forecast")
        ax.plot(p["date"], p["y"], color=th.ink, linewidth=1.1, label="Actual")
        ax.set_title(lab, pad=22 if k == 0 else 8, fontsize=8.8)
        thousands_axis(ax)
        ax.xaxis.set_major_locator(mdates.MonthLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
        if k == 0:
            legend_tl(ax, th, ncol=3)
    finish(
        fig, th, "interval-calibration", "Prediction-interval calibration",
        "Scenarios from the residual error model, fitted without the origin being scored",
        "Source: forecast.backtest_prediction (final ensemble), 300 scenarios per fit",
    )  # fmt: skip


# --------------------------------------------------------------------------- 13. final forecast
@figure("final-forecast")
def final_forecast(th: Theme, d: Data) -> None:
    fc = d.final_fc
    start = fc["date"].min()
    hist_from = start - pd.Timedelta(days=120)
    fig, axes = make_fig(8.2, nrows=4, ncols=2, sharex=True)
    flat = list(np.ravel(axes))
    for ax, w in zip(flat, d.order_wh, strict=False):
        style_ax(ax, th)
        a = d.orders[(d.orders["warehouse"] == w) & (d.orders["date"] >= hist_from)]
        f = fc[fc["warehouse"] == w].sort_values("date")
        ax.axvspan(start, f["date"].max(), color=th.grid, alpha=0.5, linewidth=0)
        holiday_lines(ax, th, d.holiday_dates(hist_from, f["date"].max(), w))
        ax.fill_between(f["date"], f["p10"], f["p90"], color=th.primary, alpha=0.18, linewidth=0)
        ax.plot(a["date"], a["orders"], color=th.ink, linewidth=1.0)
        ax.plot(f["date"], f["yhat"], color=th.primary, linewidth=1.3)
        ax.set_title(f"{w}   ·   {f['yhat'].sum():,.0f} orders forecast", pad=6, fontsize=8.5)
        thousands_axis(ax)
        ax.xaxis.set_major_locator(mdates.MonthLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    leg = flat[-1]
    leg.axis("off")
    handles = [
        Line2D([], [], color=th.ink, linewidth=1.2, label="Actual orders"),
        Line2D([], [], color=th.primary, linewidth=1.6, label="Final ensemble forecast"),
        Patch(color=th.primary, alpha=0.18, label="P10-P90 interval"),
        Patch(color=th.grid, alpha=0.7, label="Kaggle test period"),
        holiday_handle(th),
    ]
    leg.legend(handles=handles, loc="center left", fontsize=8.2, frameon=False, handlelength=1.8)
    finish(
        fig, th, "final-forecast", "Final forecast for the Kaggle test period",
        "16 March - 15 May 2024: the last 120 days of actuals, then the equal-weight ensemble "
        "with its 80% interval",
        "Source: core.daily_orders, forecast.final_forecast",
    )  # fmt: skip


# --------------------------------------------------------------------------- 14. staffing
STUDY_ORDER = ["bt_2023-03-15", "bt_2023-11-15", "bt_2024-01-14", "test_period"]
STUDY_LABEL = {
    "bt_2023-03-15": "Backtest\n2023-03-15",
    "bt_2023-11-15": "Backtest\n2023-11-15",
    "bt_2024-01-14": "Backtest\n2024-01-14",
    "test_period": "Test period\n2024-03-15",
}
STUDY_SHORT = ["Mar 23", "Nov 23", "Jan 24", "Test"]


@figure("staffing-studies")
def staffing_studies(th: Theme, d: Data) -> None:
    ev = d.evals
    oos = ev[ev["demand_set"] == "oos"]
    act = ev[ev["demand_set"] == "actual"]

    def by_kind(frame: pd.DataFrame, study: str, col: str) -> pd.Series:
        return frame[frame["study"] == study].set_index("kind")[col]

    fig, axes = make_fig(3.9, ncols=3, gridspec_kw={"width_ratios": [1.5, 1, 1]})
    ax1, ax2, ax3 = axes
    x = np.arange(len(STUDY_ORDER))
    comps = [("roster_cost", "Roster", th.slate), ("overtime_cost", "Overtime", th.blue),
             ("temp_cost", "Temps", th.purple), ("unmet_cost", "Unmet", th.primary)]  # fmt: skip
    style_ax(ax1, th)
    pos = np.zeros(len(x))
    neg = np.zeros(len(x))
    for col, lab, c in comps:
        diff = np.array([
            (by_kind(oos, s, col)["stochastic"] - by_kind(oos, s, col)["deterministic"]) / 1e3
            for s in STUDY_ORDER
        ])  # fmt: skip
        ax1.bar(x, diff, bottom=np.where(diff >= 0, pos, neg), color=c, width=0.6, label=lab)
        pos += np.where(diff >= 0, diff, 0)
        neg += np.where(diff < 0, diff, 0)
    net = [
        (
            by_kind(oos, s, "total_cost")["stochastic"]
            - by_kind(oos, s, "total_cost")["deterministic"]
        )
        / 1e3
        for s in STUDY_ORDER
    ]
    ax1.plot(
        x, net, linestyle="none", marker="D", color=th.ink, markersize=5, zorder=5, label="Net"
    )
    ax1.axhline(0, color=th.ink, linewidth=0.8)
    ax1.set_xticks(x, STUDY_SHORT, fontsize=7.6)
    ax1.set_ylabel("Stochastic minus deterministic (EUR k)")
    ax1.set_title("Where the saving comes from (out of sample)", pad=22, fontsize=8.8)
    ax1.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=5, fontsize=7.2, borderaxespad=0.2,
               columnspacing=0.8, handlelength=1.0)  # fmt: skip
    ax1.set_ylim(neg.min() * 1.15, pos.max() * 1.2)
    style_ax(ax2, th, grid="x")
    w = 0.38
    det = [
        int(ev[(ev["study"] == s) & (ev["kind"] == "deterministic")]["headcount"].iloc[0])
        for s in STUDY_ORDER
    ]
    sto = [
        int(ev[(ev["study"] == s) & (ev["kind"] == "stochastic")]["headcount"].iloc[0])
        for s in STUDY_ORDER
    ]
    yy = np.arange(len(STUDY_ORDER))[::-1]
    ax2.hlines(yy, sto, det, color=th.line, linewidth=2.2, zorder=1)
    ax2.scatter(det, yy, s=38, color=th.soft, zorder=3, label="Deterministic")
    ax2.scatter(sto, yy, s=38, color=th.primary, zorder=3, label="Stochastic")
    for y_, a_, b_ in zip(yy, det, sto, strict=True):
        ax2.text(a_ + 12, y_ + 0.22, f"{a_:,}", ha="left", fontsize=7, color=th.muted)
        ax2.text(b_ - 12, y_ - 0.34, f"{b_:,}", ha="right", fontsize=7, color=th.ink)
    ax2.set_yticks(yy, STUDY_SHORT, fontsize=7.6)
    ax2.set_xlim(1050, 1720)
    ax2.set_ylim(-0.7, len(STUDY_ORDER) - 0.3)
    ax2.set_title("Permanent headcount", pad=22, fontsize=8.8)
    ax2.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, fontsize=7.2, borderaxespad=0.2,
               handlelength=1.0, columnspacing=0.8)  # fmt: skip
    style_ax(ax3, th)
    vss = [
        (
            by_kind(oos, s, "total_cost")["deterministic"]
            - by_kind(oos, s, "total_cost")["stochastic"]
        )
        / 1e3
        for s in STUDY_ORDER
    ]
    vact = [
        np.nan
        if s == "test_period"
        else (
            by_kind(act, s, "total_cost")["deterministic"]
            - by_kind(act, s, "total_cost")["stochastic"]
        )
        / 1e3
        for s in STUDY_ORDER
    ]
    ax3.bar(x - w / 2, vss, w, color=th.teal, label="VSS, out of sample")
    ax3.bar(x + w / 2, vact, w, color=th.amber, label="On actual orders")
    ax3.axhline(0, color=th.ink, linewidth=0.8)
    ax3.set_xticks(x, STUDY_SHORT, fontsize=7.6)
    ax3.set_ylabel("Saving of stochastic (EUR k)")
    ax3.set_title("Value of the stochastic solution", pad=8, fontsize=8.8)
    ax3.legend(loc="upper left", fontsize=7.2, borderaxespad=0.2, handlelength=1.0)
    ax3.text(3 + w / 2, 2, "n/a", ha="center", fontsize=6.8, color=th.muted)
    finish(
        fig, th, "staffing-studies", "Deterministic vs stochastic staffing plans",
        "Four studies; plans priced against 200 unseen demand scenarios and, for backtests, "
        "against the actual orders",
        "Source: optim.plan, optim.plan_evaluation (synthetic labour assumptions)",
    )  # fmt: skip


@figure("staffing-flexibility")
def staffing_flexibility(th: Theme, d: Data) -> None:
    fig, (ax1, ax2) = make_fig(3.9, ncols=2)
    x = np.arange(len(FLEXIBILITY))
    labels = [f[0] for f in FLEXIBILITY]
    style_ax(ax1, th)
    vss = [f[3] for f in FLEXIBILITY]
    ax1.bar(x, vss, color=[th.teal] * 3 + [th.primary], width=0.58)
    for xi, v in enumerate(vss):
        ax1.text(xi, v + 0.5, f"EUR {v}k", ha="center", fontsize=7.8, color=th.ink)
    ax1.set_xticks(x, labels, fontsize=6.8)
    ax1.set_ylabel("VSS, out of sample (EUR k)")
    ax1.set_title("Value of planning for uncertainty", pad=22)
    ax1.set_ylim(0, 36)
    style_ax(ax2, th, grid="x")
    det = [f[1] for f in FLEXIBILITY]
    sto = [f[2] for f in FLEXIBILITY]
    yy = np.arange(len(FLEXIBILITY))[::-1]
    ax2.hlines(yy, sto, det, color=th.line, linewidth=2.4, zorder=1)
    ax2.scatter(det, yy, s=44, color=th.soft, zorder=3, label="Deterministic plan")
    ax2.scatter(sto, yy, s=44, color=th.primary, zorder=3, label="Stochastic plan")
    for y_, a_, b_ in zip(yy, det, sto, strict=True):
        ax2.text(a_, y_ + 0.2, f"{a_:,}", ha="center", fontsize=7.4, color=th.muted)
        ax2.text(b_, y_ - 0.34, f"{b_:,}", ha="center", fontsize=7.4, color=th.ink)
    ax2.set_yticks(yy, labels, fontsize=7)
    ax2.set_xlim(1440, 1640)
    ax2.set_ylim(-0.7, len(FLEXIBILITY) - 0.3)
    ax2.set_xlabel("Permanent headcount")
    ax2.set_title("The stochastic roster flips from leaner to larger", pad=22)
    ax2.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, fontsize=7.5, borderaxespad=0.2)
    finish(
        fig, th, "staffing-flexibility", "When does planning for uncertainty pay?",
        "Test period, recourse options shrinking from left to right",
        "Source: scripts/vss_sensitivity.py (documented results; 100 evaluation scenarios), "
        "not recomputed here",
    )  # fmt: skip


# --------------------------------------------------------------------------- 15. daily hours / roster
PATTERN_DAYS = ["mo", "tu", "we", "th", "fr", "sa", "su"]
DAY_NAMES = dict(zip(PATTERN_DAYS, ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], strict=True))


def _pattern_label(p: str) -> str:
    off = p.replace("off_", "")
    return f"off {DAY_NAMES[off[:2]]} + {DAY_NAMES[off[2:]]}"


@figure("daily-hours")
def daily_hours(th: Theme, d: Data) -> None:
    wh = "Prague_1"
    plan = "test_period:stochastic"
    daily = repo.plan_daily(d.engine, plan, wh)
    daily["date"] = pd.to_datetime(daily["date"])
    g = daily.groupby("date")[["required", "rostered", "overtime", "temp", "unmet"]].sum()
    roster = repo.plan_roster(d.engine, plan)
    roster = roster[roster["warehouse"] == wh]
    fig = plt.figure(figsize=(9.2, 7.4))
    gs = fig.add_gridspec(2, 2, height_ratios=[1.25, 1], width_ratios=[1.25, 1])
    ax = fig.add_subplot(gs[0, :])
    style_ax(ax, th)
    holiday_lines(ax, th, d.holiday_dates(g.index.min(), g.index.max(), wh))
    x = g.index
    base = g["rostered"]
    ax.fill_between(x, base, base + g["overtime"], color=th.blue, alpha=0.85, linewidth=0,
                    label="Overtime")  # fmt: skip
    ax.fill_between(x, base + g["overtime"], base + g["overtime"] + g["temp"], color=th.purple,
                    alpha=0.9, linewidth=0, label="Temps")  # fmt: skip
    top = base + g["overtime"] + g["temp"]
    ax.fill_between(x, top, top + g["unmet"], color=th.primary, linewidth=0, label="Unmet")
    ax.plot(x, base, color=th.slate, linewidth=1.6, label="Rostered (permanent)")
    ax.plot(x, g["required"], color=th.ink, linewidth=1.0, linestyle=(0, (1.5, 1.5)),
            label="Required hours")  # fmt: skip
    ax.set_ylabel("Hours per day (all shifts)")
    thousands_axis(ax)
    h, lab = ax.get_legend_handles_labels()
    h.append(holiday_handle(th))
    lab.append("Holiday")
    ax.legend(h, lab, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=6, borderaxespad=0.2,
              handlelength=1.4)  # fmt: skip
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.set_title("Prague_1, stochastic plan: hours required vs covered, test period (axis starts at 1,800)",
                 pad=22)  # fmt: skip
    ax.set_ylim(1800, None)

    axh = fig.add_subplot(gs[1, 0])
    pv = roster.pivot_table(index="pattern", columns="shift", values="workers", aggfunc="sum")
    pv = pv.reindex(columns=["early", "late", "night"]).fillna(0)
    pv = pv.loc[pv.sum(axis=1).sort_values(ascending=False).index]
    pv = pv[pv.sum(axis=1) > 0].head(12)
    cmap = LinearSegmentedColormap.from_list("w", [th.surface, th.primary])
    vmax = max(float(pv.to_numpy().max()), 1.0)
    axh.imshow(pv.to_numpy(), cmap=cmap, vmin=0, vmax=vmax, aspect="auto")
    axh.set_xticks(range(3), ["Early", "Late", "Night"])
    axh.set_yticks(range(len(pv)), [_pattern_label(p) for p in pv.index], fontsize=7.4)
    for i in range(pv.shape[0]):
        for j in range(3):
            v = int(pv.iloc[i, j])
            if v:
                axh.text(j, i, str(v), ha="center", va="center", fontsize=7.6,
                         color=th.ink if v < vmax * 0.55 else "#ffffff")  # fmt: skip
    for s in axh.spines.values():
        s.set_visible(False)
    axh.set_title("Workers by weekly pattern and shift (top 12)", pad=8, fontsize=8.8)
    axh.tick_params(length=0)

    axp = fig.add_subplot(gs[1, 1])
    present = np.zeros((3, 7))
    for _, r in roster.iterrows():
        off = r["pattern"].replace("off_", "")
        offs = {PATTERN_DAYS.index(off[:2]), PATTERN_DAYS.index(off[2:])}
        si = ["early", "late", "night"].index(r["shift"])
        for dow in range(7):
            if dow not in offs:
                present[si, dow] += r["workers"]
    style_ax(axp, th)
    w = 0.26
    for si, (lab_s, c) in enumerate(
        zip(["Early", "Late", "Night"], [th.blue, th.slate, th.purple], strict=True)
    ):
        axp.bar(np.arange(7) + (si - 1) * w, present[si], w, color=c, label=lab_s)
    axp.set_xticks(range(7), list(DAY_NAMES.values()))
    axp.set_title("Permanent workers present", pad=22, fontsize=8.8)
    legend_tl(axp, th, ncol=3)
    finish(
        fig, th, "daily-hours", "A stochastic roster in practice",
        "Permanent roster, overtime and temps against the hours the forecast requires",
        "Source: optim.plan_daily, optim.plan_roster (test_period:stochastic, synthetic labour "
        "assumptions)",
    )  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate the documentation figures.")
    ap.add_argument("--only", nargs="*", help="figure names to build (default: all)")
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args(argv)
    if args.list:
        print("\n".join(FIGURES))
        return 0
    names = args.only or list(FIGURES)
    unknown = [n for n in names if n not in FIGURES]
    if unknown:
        print(f"unknown figure(s): {unknown}; available: {list(FIGURES)}", file=sys.stderr)
        return 2
    d = Data(create_engine(get_settings().database_url))
    for name in names:
        for th in THEMES:
            apply_theme(th)
            FIGURES[name](th, d)
        print(f"  {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
