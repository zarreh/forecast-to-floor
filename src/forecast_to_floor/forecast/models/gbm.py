"""Global direct multi-horizon gradient-boosted trees (LightGBM, XGBoost)."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from forecast_to_floor.forecast.features.builder import FeatureBuilder, FeatureFrame
from forecast_to_floor.forecast.panel import ForecastContext

LIGHTGBM_DEFAULTS: dict[str, Any] = {
    "objective": "l2",
    "learning_rate": 0.03,
    "n_estimators": 1200,
    "num_leaves": 31,
    "min_child_samples": 100,
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.8,
    "reg_lambda": 1.0,
    "verbose": -1,
    "n_jobs": 8,
    "random_state": 42,
}
XGBOOST_DEFAULTS: dict[str, Any] = {
    "objective": "reg:squarederror",
    "learning_rate": 0.03,
    "n_estimators": 1200,
    "max_depth": 6,
    "min_child_weight": 20,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "reg_lambda": 1.0,
    "tree_method": "hist",
    "enable_categorical": True,
    "max_cat_to_onehot": 1,
    "n_jobs": 8,
    "random_state": 42,
}
# Options consumed by the forecaster itself rather than passed to the library.
OWN_OPTIONS = ("weight_by_level", "separate_young_days")


class GBMForecaster:
    """Fits one global model on sub-origin rows and predicts all targets in one pass.

    ``weight_by_level`` multiplies sample weights by the origin level. With a ratio target and an
    L1 objective this minimises Σ|ŷ - y| in orders, i.e. WMAPE.

    ``separate_young_days`` (Round 5): warehouses with less history than this at the cutoff get
    their own model, trained on the young warehouses' rows only; the rest use the global model.
    """

    def __init__(self, spec: Any) -> None:
        self.name: str = spec.label
        self.engine: str = spec.type
        self.builder = FeatureBuilder(spec.features)
        params = dict(spec.params)
        self.weight_by_level = bool(params.pop("weight_by_level", False))
        young = params.pop("separate_young_days", None)
        self.separate_young_days: int | None = int(young) if young is not None else None
        defaults = LIGHTGBM_DEFAULTS if self.engine == "lightgbm" else XGBOOST_DEFAULTS
        self.params = {**defaults, **params}
        self.model_: Any = None
        self.feature_names_: list[str] = []
        # The last prediction rows and raw outputs, kept so they can be explained (TreeSHAP).
        self.pred_: FeatureFrame | None = None
        self.raw_: np.ndarray | None = None
        self.young_model_: Any = None
        self.young_rows_: np.ndarray | None = None

    def _make(self) -> Any:
        if self.engine == "lightgbm":
            import lightgbm as lgb

            return lgb.LGBMRegressor(**self.params)
        import xgboost as xgb

        return xgb.XGBRegressor(**self.params)

    def fit_predict(self, ctx: ForecastContext) -> pd.DataFrame:
        """Fit one global model on sub-origin rows and predict all targets."""
        train, pred = self.builder.build(ctx)
        weight = train.weight * (train.level if self.weight_by_level else 1.0)
        model = self._make()
        model.fit(train.X, train.y, sample_weight=weight)
        raw = np.asarray(model.predict(pred.X), dtype=float)
        self.young_model_, self.young_rows_ = None, None
        young = self._young_warehouses(ctx)
        if young and train.y is not None:
            rows = train.keys["warehouse"].isin(young).to_numpy()
            targets = pred.keys["warehouse"].isin(young).to_numpy()
            if rows.any() and targets.any():
                young_model = self._make()
                young_model.fit(train.X[rows], train.y[rows], sample_weight=weight[rows])
                raw[targets] = np.asarray(young_model.predict(pred.X[targets]), dtype=float)
                self.young_model_, self.young_rows_ = young_model, targets
        yhat = self.builder.inverse(raw, pred.level)
        self.model_ = model
        self.feature_names_ = list(train.X.columns)
        self.pred_, self.raw_ = pred, raw
        return pred.keys[["warehouse", "date"]].assign(yhat=yhat)

    def _young_warehouses(self, ctx: ForecastContext) -> list[str]:
        if self.separate_young_days is None:
            return []
        first = ctx.history.groupby("warehouse")["date"].min()
        age = (ctx.cutoff - first).dt.days
        return sorted(age[age < self.separate_young_days].index)

    def feature_importance(self) -> pd.Series:
        """Gain-based importance of the last fitted model, normalised to sum to 1."""
        if self.engine == "lightgbm":
            gain = self.model_.booster_.feature_importance(importance_type="gain")
            imp = pd.Series(gain, index=self.feature_names_)
        else:
            scores = self.model_.get_booster().get_score(importance_type="total_gain")
            imp = pd.Series(scores).reindex(self.feature_names_).fillna(0.0)
        return (imp / imp.sum()).sort_values(ascending=False)

    def shap_values(self) -> np.ndarray:
        """Exact TreeSHAP values of the last prediction rows, in the model's target units.

        Returns:
            One column per feature (in ``pred_.X`` order) and the expected value last; each row
            sums to the raw prediction. Rows predicted by the young-warehouse model use its values.
        """
        if self.pred_ is None:
            raise RuntimeError("Call fit_predict before shap_values")
        X = self.pred_.X
        out = self._contributions(self.model_, X)
        if self.young_model_ is not None and self.young_rows_ is not None:
            out[self.young_rows_] = self._contributions(self.young_model_, X[self.young_rows_])
        return out

    def _contributions(self, model: Any, X: pd.DataFrame) -> np.ndarray:
        if self.engine == "lightgbm":
            return np.asarray(model.predict(X, pred_contrib=True), dtype=float)
        import xgboost as xgb

        matrix = xgb.DMatrix(X, enable_categorical=True)
        return np.asarray(model.get_booster().predict(matrix, pred_contribs=True), dtype=float)
