"""Per-forecast explanations of the tree models (TreeSHAP), in orders.

The tree models predict a transformed target relative to the recent level, so TreeSHAP values
come out in that space. For ``log_ratio`` they add up to ``log(ŷ / level)``; the logarithmic mean
``Λ = (ŷ - level) / ln(ŷ / level)`` turns every term into orders with its sign kept and the parts
summing exactly to ``ŷ - level`` (the LMDI split). Members are averaged with their ensemble
weights, and whatever the non-tree members (TFT) add on top is reported as one *blend* term, so
each day reads::

    recent level + model baseline + Σ feature families + blend = final forecast

exactly. Explanations are computed on the final model after selection and never feed back into
tuning or feature choice.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy import Engine, text
from sqlalchemy.dialects.postgresql import JSONB

from forecast_to_floor.forecast.features.builder import GROUP_COLUMNS, TargetMode
from forecast_to_floor.forecast.models.gbm import GBMForecaster

HORIZON = "Horizon"
FAMILY_OF_GROUP: dict[str, str] = {
    "history": "Recent pattern",
    "calendar": "Calendar",
    "holiday": "Holidays & closures",
    "holiday_ahead": "Holidays & closures",
    "holiday_event": "Holidays & closures",
    "yoy": "Last year",
    "young": "Trend & age",
    "young_age": "Trend & age",
    "trend": "Trend & age",
    "user_activity": "User activity",
    "static": "Warehouse",
}
FAMILIES: tuple[str, ...] = (*dict.fromkeys(FAMILY_OF_GROUP.values()), HORIZON)
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
FLAGS = frozenset(
    {
        "holiday",
        "shops_closed",
        "winter_school_holidays",
        "school_holidays",
        "off_next1",
        "off_prev1",
        "off_next3",
        "off_prev3",
        "next_off_closed",
    }
)
BLEND_LABELS = {"tft": "TFT", "arima": "ARIMA", "prophet": "Prophet"}
# TreeSHAP values must add up to the raw prediction; XGBoost works in float32.
LOCAL_ACCURACY_TOL = 1e-4


def feature_family(feature: str) -> str:
    """The display family of a model feature (``Calendar``, ``Holidays & closures`` …)."""
    if feature == "horizon":
        return HORIZON
    for group, columns in GROUP_COLUMNS.items():
        if feature in columns:
            return FAMILY_OF_GROUP[group]
    raise KeyError(f"Unknown feature {feature!r}")


def format_value(feature: str, value: Any) -> str | None:
    """A feature value as people read it: weekday and month names, yes/no flags, 4 digits."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    if isinstance(value, str):
        return value
    number = float(value)
    if feature in ("dow", "origin_dow") and number.is_integer() and 0 <= number <= 6:
        return WEEKDAYS[int(number)]
    if feature == "month" and number.is_integer() and 1 <= number <= 12:
        return MONTHS[int(number) - 1]
    if feature in FLAGS:
        return "yes" if number else "no"
    return str(int(number)) if number.is_integer() else f"{number:.4g}"


def log_mean(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Logarithmic mean ``(a - b) / ln(a / b)`` of positive arrays, ``(a + b) / 2`` when a ≈ b."""
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    ln = np.log(a / b)
    close = np.abs(ln) < 1e-9
    return np.asarray(np.where(close, (a + b) / 2, (a - b) / np.where(close, 1.0, ln)), dtype=float)


def to_orders(
    phi: np.ndarray, yhat: np.ndarray, level: np.ndarray, target: TargetMode
) -> tuple[np.ndarray, np.ndarray]:
    """Turn SHAP values in the target's units into orders.

    Args:
        phi: SHAP values, one row per forecast and one column per feature (no expected value).
        yhat: The model's forecast in orders.
        level: The recent level the target is relative to.
        target: The feature builder's target transform.

    Returns:
        ``(baseline, contributions)`` in orders, with ``baseline + contributions.sum(1)`` equal
        to ``yhat - level``. The baseline is the model's expected value (plus float noise).
    """
    if target == "ratio":
        contributions = phi * level[:, None]
    elif target == "raw":
        contributions = phi.copy()
    else:
        contributions = phi * log_mean(yhat, level)[:, None]
    return (yhat - level) - contributions.sum(axis=1), contributions


@dataclass(frozen=True)
class MemberExplanation:
    """One tree model's forecast split into orders per feature."""

    keys: pd.DataFrame  # warehouse, date
    level: np.ndarray
    yhat: np.ndarray
    baseline: np.ndarray
    contributions: pd.DataFrame  # orders, one column per feature
    inputs: pd.DataFrame  # the feature values
    max_error: float  # TreeSHAP local accuracy, in target units


def explain_member(model: GBMForecaster) -> MemberExplanation:
    """Explain the last ``fit_predict`` of a tree model.

    Raises:
        RuntimeError: If TreeSHAP values don't add up to the model's raw prediction.
    """
    pred, raw = model.pred_, model.raw_
    if pred is None or raw is None:
        raise RuntimeError("Call fit_predict before explaining the model")
    shap = model.shap_values()
    error = float(np.abs(shap.sum(axis=1) - raw).max())
    if error > LOCAL_ACCURACY_TOL:
        raise RuntimeError(f"TreeSHAP values of {model.name} miss the prediction by {error:.2g}")
    yhat = model.builder.inverse(raw, pred.level)
    baseline, contributions = to_orders(shap[:, :-1], yhat, pred.level, model.builder.cfg.target)
    return MemberExplanation(
        keys=pred.keys[["warehouse", "date"]].reset_index(drop=True),
        level=np.asarray(pred.level, dtype=float),
        yhat=yhat,
        baseline=baseline,
        contributions=pd.DataFrame(contributions, columns=pred.X.columns),
        inputs=pred.X.reset_index(drop=True),
        max_error=error,
    )


@dataclass(frozen=True)
class Explanation:
    """The final forecast per day split into level, baseline, features and the blend."""

    rows: pd.DataFrame  # warehouse, date, level, baseline, trees_yhat, blend, yhat
    contributions: pd.DataFrame  # warehouse, date, feature, family, value, contribution
    tree_share: float
    max_error: float


def combine(
    members: Sequence[tuple[MemberExplanation, float]], final: pd.DataFrame, total_weight: float
) -> Explanation:
    """Average tree members by weight and reconcile them with the final forecast.

    Args:
        members: Each tree member's explanation and its ensemble weight.
        final: ``warehouse, date, yhat`` of the stored final forecast.
        total_weight: Sum of all positive ensemble weights (tree and non-tree members).

    Returns:
        Rows whose ``level + baseline + Σ contributions + blend`` equals the final ``yhat``.
    """
    if not members:
        raise ValueError("No tree members to explain")
    first = members[0][0]
    keys = first.keys
    tree_weight = sum(w for _, w in members)
    for m, _ in members[1:]:
        if not m.keys.equals(keys):
            raise ValueError("Tree members forecast different rows")
        if not np.allclose(m.level, first.level, rtol=1e-9, equal_nan=True):
            raise ValueError("Tree members use different recent levels")

    def mean(get: Any) -> Any:
        return sum(get(m) * w for m, w in members) / tree_weight

    features = list(dict.fromkeys(c for m, _ in members for c in m.contributions.columns))
    contributions = mean(lambda m: m.contributions.reindex(columns=features, fill_value=0.0))
    inputs = first.inputs.reindex(columns=features)
    for m, _ in members[1:]:
        inputs = inputs.combine_first(m.inputs.reindex(columns=features))
    rows = keys.assign(
        level=first.level, baseline=mean(lambda m: m.baseline), trees_yhat=mean(lambda m: m.yhat)
    )
    final_yhat = keys.merge(final[["warehouse", "date", "yhat"]], how="left")["yhat"]
    if final_yhat.isna().any():
        raise ValueError("The final forecast is missing rows the tree models explain")
    rows["yhat"] = final_yhat.to_numpy()
    rows["blend"] = rows["yhat"] - rows["trees_yhat"]

    # Feature columns include "warehouse", so the row keys melt under names no feature uses.
    ids = {"_wh": keys["warehouse"], "_day": keys["date"]}
    long = contributions.assign(**ids).melt(
        id_vars=list(ids), var_name="feature", value_name="contribution"
    )
    shown = inputs.assign(**ids).melt(id_vars=list(ids), var_name="feature", value_name="raw")
    long = long.merge(shown, on=[*ids, "feature"]).rename(
        columns={"_wh": "warehouse", "_day": "date"}
    )
    long["value"] = [format_value(f, v) for f, v in zip(long["feature"], long["raw"], strict=True)]
    long["family"] = long["feature"].map(feature_family)
    return Explanation(
        rows=rows[["warehouse", "date", "level", "baseline", "trees_yhat", "blend", "yhat"]],
        contributions=long[["warehouse", "date", "feature", "family", "value", "contribution"]],
        tree_share=tree_weight / total_weight,
        max_error=max(m.max_error for m, _ in members),
    )


def blend_label(types: Sequence[str]) -> str:
    """Name of the non-tree members' term, e.g. ``TFT``; empty when there are none."""
    return " + ".join(dict.fromkeys(BLEND_LABELS.get(t, t) for t in types))


def store_explanation(
    engine: Engine,
    run_name: str,
    explanation: Explanation,
    tree_members: dict[str, float],
    blend: str,
    refit: bool,
) -> None:
    """Replace the stored explanation of ``run_name`` (three ``forecast.final_explain*`` tables)."""
    meta = pd.DataFrame(
        [
            {
                "run_name": run_name,
                "method": "TreeSHAP (native), log-mean split to orders, weighted over tree members",
                "tree_members": tree_members,
                "tree_share": explanation.tree_share,
                "blend_label": blend,
                "refit": refit,
                "max_shap_error": explanation.max_error,
                "created_at": dt.datetime.now(dt.UTC),
            }
        ]
    )
    rows = explanation.rows.assign(run_name=run_name, date=explanation.rows["date"].dt.date)
    parts = explanation.contributions.assign(
        run_name=run_name, date=explanation.contributions["date"].dt.date
    )
    with engine.begin() as conn:
        conn.execute(
            text("DELETE FROM forecast.final_explain_run WHERE run_name = :r"), {"r": run_name}
        )
        meta.to_sql(
            "final_explain_run",
            conn,
            schema="forecast",
            if_exists="append",
            index=False,
            dtype={"tree_members": JSONB},
        )
        rows.to_sql("final_explanation", conn, schema="forecast", if_exists="append", index=False)
        parts.to_sql(
            "final_contribution",
            conn,
            schema="forecast",
            if_exists="append",
            index=False,
            chunksize=5000,
            method="multi",
        )
