from typing import ClassVar

import pandas as pd
import pytest

from forecast_to_floor.forecast import metrics
from forecast_to_floor.forecast.backtest import (
    BacktestConfig,
    build_targets,
    forecast_future,
    run_backtest,
)
from forecast_to_floor.forecast.panel import TRAIN_ONLY_CALENDAR_COLUMNS, ForecastContext, Panel

CFG = BacktestConfig(
    horizon_days=28,
    min_history_days=90,
    tuning_origins=(pd.Timestamp("2023-06-30"), pd.Timestamp("2023-09-30")),
    confirm_origins=(pd.Timestamp("2023-12-03"),),
)


class SpyNaive:
    """Same-weekday mean of the last 4 weeks; records what it was allowed to see."""

    name = "spy_naive"
    seen: ClassVar[list[ForecastContext]] = []

    def fit_predict(self, ctx: ForecastContext) -> pd.DataFrame:
        SpyNaive.seen.append(ctx)
        recent = ctx.history[ctx.history["date"] > ctx.cutoff - pd.Timedelta(days=28)]
        prof = (
            recent.assign(dow=recent["date"].dt.day_of_week)
            .groupby(["warehouse", "dow"])["orders"]
            .mean()
            .rename("yhat")
            .reset_index()
        )
        out = ctx.targets.assign(dow=ctx.targets["date"].dt.day_of_week)
        return out.merge(prof, on=["warehouse", "dow"], how="left").drop(columns="dow")


class DropsARow(SpyNaive):
    name = "drops_a_row"

    def fit_predict(self, ctx: ForecastContext) -> pd.DataFrame:
        return super().fit_predict(ctx).iloc[1:]


def test_context_hides_the_future(panel: Panel) -> None:
    cutoff = pd.Timestamp("2023-06-30")
    targets = build_targets(panel, cutoff, 28, 90)
    ctx = panel.context(cutoff, targets)
    assert ctx.history["date"].max() == cutoff
    future = ctx.calendar[ctx.calendar["date"] > cutoff]
    past = ctx.calendar[ctx.calendar["date"] <= cutoff]
    assert future[TRAIN_ONLY_CALENDAR_COLUMNS].isna().all(axis=None)
    assert past[TRAIN_ONLY_CALENDAR_COLUMNS].notna().all(axis=None)
    assert "orders" not in ctx.targets.columns


def test_context_rejects_targets_on_or_before_cutoff(panel: Panel) -> None:
    targets = pd.DataFrame({"warehouse": ["Old_1"], "date": [pd.Timestamp("2023-06-30")]})
    with pytest.raises(ValueError, match="after the cutoff"):
        panel.context(pd.Timestamp("2023-06-30"), targets)


def test_targets_respect_window_and_min_history(panel: Panel) -> None:
    cutoff = pd.Timestamp("2023-12-03")
    targets = build_targets(panel, cutoff, 28, 90)
    assert set(targets["warehouse"]) == {"Old_1"}  # Young_1 has < 90 days of history
    assert targets["date"].min() == cutoff + pd.Timedelta(days=1)
    assert targets["date"].max() == pd.Timestamp("2023-12-31")
    with_young = build_targets(panel, cutoff, 28, 30)
    assert set(with_young["warehouse"]) == {"Old_1", "Young_1"}


def test_run_backtest_never_shows_data_after_the_origin(panel: Panel) -> None:
    SpyNaive.seen = []
    pred = run_backtest(SpyNaive, panel, CFG, split="all")
    assert [c.cutoff for c in SpyNaive.seen] == sorted(CFG.tuning_origins + CFG.confirm_origins)
    for ctx in SpyNaive.seen:
        assert ctx.history["date"].max() <= ctx.cutoff
    assert set(pred["split"]) == {"tuning", "confirm"}
    assert pred["horizon"].between(1, 28).all()
    assert {"horizon_week", "dow", "day_type"} <= set(pred.columns)
    summary = metrics.summarize(pred)
    assert summary["n_origins"] == 3
    assert 0 < summary["wmape_mean"] < 0.1


def test_run_backtest_rejects_incomplete_predictions(panel: Panel) -> None:
    with pytest.raises(ValueError, match="do not match"):
        run_backtest(DropsARow, panel, CFG)


def test_forecast_future_uses_all_history(panel: Panel) -> None:
    targets = pd.DataFrame({"warehouse": "Old_1", "date": pd.date_range("2024-01-01", periods=10)})
    SpyNaive.seen = []
    out = forecast_future(SpyNaive, panel, targets)
    assert SpyNaive.seen[0].cutoff == pd.Timestamp("2023-12-31")
    assert out["horizon"].tolist() == list(range(1, 11))


def test_config_file_keeps_confirm_origins_after_tuning_origins_overlap_free() -> None:
    cfg = BacktestConfig.from_yaml()
    assert cfg.horizon_days == 61
    assert not set(cfg.tuning_origins) & set(cfg.confirm_origins)
    last_train_day = pd.Timestamp("2024-03-15")
    for origin, _ in cfg.origins("all"):
        assert origin + pd.Timedelta(days=cfg.horizon_days) <= last_train_day
