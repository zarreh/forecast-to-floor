"""Model specifications and the registry that turns them into forecaster factories."""

from __future__ import annotations

from functools import partial
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from forecast_to_floor.forecast.backtest import Forecaster, ForecasterFactory
from forecast_to_floor.forecast.features.builder import FeatureConfig

ModelType = Literal["lightgbm", "xgboost", "arima", "prophet", "tft"]


class ModelSpec(BaseModel):
    """What to train: model family, its parameters and (for GBMs) the feature setup."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    type: ModelType
    name: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    features: FeatureConfig = Field(default_factory=FeatureConfig)

    @property
    def label(self) -> str:
        return self.name or self.type


def _create(spec: ModelSpec) -> Forecaster:
    if spec.type in ("lightgbm", "xgboost"):
        from forecast_to_floor.forecast.models.gbm import GBMForecaster

        return GBMForecaster(spec)
    if spec.type == "arima":
        from forecast_to_floor.forecast.models.stats import ArimaForecaster

        return ArimaForecaster(spec)
    if spec.type == "prophet":
        from forecast_to_floor.forecast.models.stats import ProphetForecaster

        return ProphetForecaster(spec)
    from forecast_to_floor.forecast.models.tft import TFTForecaster

    return TFTForecaster(spec)


def build_factory(spec: ModelSpec) -> ForecasterFactory:
    """A picklable zero-argument factory, so backtests can run origins in parallel."""
    return partial(_create, spec)
