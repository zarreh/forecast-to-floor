import pandas as pd
import pytest

from forecast_to_floor.forecast import metrics
from forecast_to_floor.forecast.backtest import BacktestConfig, run_backtest
from forecast_to_floor.forecast.features.builder import FeatureConfig
from forecast_to_floor.forecast.models import ModelSpec, build_factory
from forecast_to_floor.forecast.panel import Panel

CFG = BacktestConfig(
    horizon_days=28,
    min_history_days=90,
    tuning_origins=(pd.Timestamp("2023-09-30"),),
    confirm_origins=(),
)
SMALL_GBM = {"n_estimators": 50, "n_jobs": 2}
FEATURES = FeatureConfig(horizon_days=28, origin_stride=7)


def _score(spec: ModelSpec, panel: Panel) -> float:
    pred = run_backtest(build_factory(spec), panel, CFG)
    return metrics.summarize(pred)["wmape_mean"]


@pytest.mark.parametrize("engine", ["lightgbm", "xgboost"])
def test_gbm_learns_the_synthetic_pattern(panel: Panel, engine: str) -> None:
    spec = ModelSpec(type=engine, params=SMALL_GBM, features=FEATURES)
    assert _score(spec, panel) < 0.05


def test_gbm_level_weighting_and_importance(panel: Panel) -> None:
    from forecast_to_floor.forecast.models.gbm import GBMForecaster

    spec = ModelSpec(
        type="lightgbm",
        params={**SMALL_GBM, "objective": "l1", "weight_by_level": True},
        features=FEATURES,
    )
    model = build_factory(spec)()
    assert isinstance(model, GBMForecaster)
    targets = pd.DataFrame({"warehouse": "Old_1", "date": pd.date_range("2023-10-01", periods=28)})
    model.fit_predict(panel.context(pd.Timestamp("2023-09-30"), targets))
    importance = model.feature_importance()
    assert importance.sum() == pytest.approx(1.0)
    assert "lightgbm" not in model.params and "weight_by_level" not in model.params


@pytest.mark.slow
@pytest.mark.parametrize(
    "spec",
    [
        ModelSpec(type="arima", params={"max_history_days": 200}),
        ModelSpec(type="prophet"),
        ModelSpec(type="tft", params={"h": 28, "input_size": 28, "max_steps": 5}),
    ],
    ids=["arima", "prophet", "tft"],
)
def test_per_series_models_produce_valid_forecasts(panel: Panel, spec: ModelSpec) -> None:
    assert _score(spec, panel) < 0.5


def test_gbm_separate_young_model(panel: Panel) -> None:
    from forecast_to_floor.forecast.models.gbm import GBMForecaster

    spec = ModelSpec(
        type="lightgbm",
        params={**SMALL_GBM, "separate_young_days": 200},
        features=FEATURES,
    )
    model = build_factory(spec)()
    assert isinstance(model, GBMForecaster)
    cutoff = pd.Timestamp("2023-12-03")
    assert model._young_warehouses(panel.context(cutoff, _targets(cutoff))) == ["Young_1"]
    out = model.fit_predict(panel.context(cutoff, _targets(cutoff)))
    assert out["yhat"].notna().all() and set(out["warehouse"]) == {"Old_1", "Young_1"}
    assert "separate_young_days" not in model.params


def _targets(cutoff: pd.Timestamp) -> pd.DataFrame:
    dates = pd.date_range(cutoff + pd.Timedelta(days=1), periods=14)
    return pd.concat([pd.DataFrame({"warehouse": w, "date": dates}) for w in ["Old_1", "Young_1"]])
