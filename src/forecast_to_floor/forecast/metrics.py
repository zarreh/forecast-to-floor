"""Accuracy metrics and breakdowns.

* **WMAPE** = Σ|ŷ - y| / Σy, the main metric; robust to scale differences between warehouses.
* **Bias**  = Σ(ŷ - y) / Σy; positive means over-forecasting.
* **MAPE**  = mean(|ŷ - y| / y), the Kaggle competition metric, reported for parity.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

DOW_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
DEFAULT_BREAKDOWNS: tuple[str, ...] = ("warehouse", "horizon_week", "dow", "day_type")


def wmape(y: pd.Series, yhat: pd.Series) -> float:
    """Weighted MAPE, ``Σ|ŷ - y| / Σy``: errors weighted by volume (the main metric)."""
    return float(np.abs(yhat - y).sum() / y.sum())


def bias(y: pd.Series, yhat: pd.Series) -> float:
    """Signed error ``Σ(ŷ - y) / Σy``; positive means the forecast is too high."""
    return float((yhat - y).sum() / y.sum())


def mape(y: pd.Series, yhat: pd.Series) -> float:
    """Mean absolute percentage error, ``mean(|ŷ - y| / y)`` (the Kaggle metric)."""
    return float((np.abs(yhat - y) / y).mean())


def score(frame: pd.DataFrame) -> dict[str, float]:
    """WMAPE, bias, MAPE and row count of one prediction frame.

    Args:
        frame: Rows with columns ``y`` (actual) and ``yhat`` (forecast).

    Returns:
        ``{"wmape", "bias", "mape", "n"}``.
    """
    y, yhat = frame["y"], frame["yhat"]
    return {
        "wmape": wmape(y, yhat),
        "bias": bias(y, yhat),
        "mape": mape(y, yhat),
        "n": float(len(frame)),
    }


def add_breakdown_columns(pred: pd.DataFrame, calendar: pd.DataFrame) -> pd.DataFrame:
    """Add ``horizon_week``, ``dow``, ``month`` and ``day_type`` to a prediction frame.

    ``day_type`` is one of ``holiday``, ``shops_closed``, ``pre_holiday``, ``post_holiday``
    or ``regular``, in that order of precedence.
    """
    cal = calendar[["warehouse", "date", "holiday", "shops_closed"]].sort_values(
        ["warehouse", "date"]
    )
    hol = cal["holiday"].astype(bool)
    closed = cal["shops_closed"].astype(bool)
    grp_hol = hol.groupby(cal["warehouse"])
    grp_closed = closed.groupby(cal["warehouse"])
    next_off = grp_hol.shift(-1, fill_value=False) | grp_closed.shift(-1, fill_value=False)
    prev_off = grp_hol.shift(1, fill_value=False) | grp_closed.shift(1, fill_value=False)
    cal = cal.assign(
        day_type=np.select(
            [hol, closed, next_off, prev_off],
            ["holiday", "shops_closed", "pre_holiday", "post_holiday"],
            default="regular",
        )
    )[["warehouse", "date", "day_type"]]
    out = pred.merge(cal, on=["warehouse", "date"], how="left")
    out["day_type"] = out["day_type"].fillna("regular")
    out["horizon_week"] = (out["horizon"] - 1) // 7 + 1
    out["dow"] = pd.Categorical(
        out["date"].dt.day_of_week.map(dict(enumerate(DOW_NAMES))),
        categories=DOW_NAMES,
        ordered=True,
    )
    out["month"] = out["date"].dt.month
    if "holiday_name" in calendar.columns:
        out = _add_next_off(out, calendar)
    return out


def _add_next_off(out: pd.DataFrame, calendar: pd.DataFrame) -> pd.DataFrame:
    """``next_off``: the group of the day off 1-3 days ahead (e.g. ``christmas_eve``), else
    ``none``; slices the pre-holiday error by which holiday is coming."""
    from forecast_to_floor.forecast.features.calendar import holiday_ahead_features

    ahead = holiday_ahead_features(calendar)
    cal = calendar[["warehouse", "date", "holiday", "shops_closed"]]
    off = cal["holiday"].astype(bool) | cal["shops_closed"].astype(bool)
    days = (
        cal.assign(off_date=cal["date"].where(off))
        .sort_values(["warehouse", "date"])
        .groupby("warehouse")["off_date"]
        .transform(lambda s: s.shift(-1)[::-1].ffill()[::-1])
    )
    gap = (days - cal["date"]).dt.days
    near = pd.DataFrame(
        {"warehouse": cal["warehouse"], "date": cal["date"], "gap": gap.to_numpy()}
    ).merge(ahead[["warehouse", "date", "next_off_group"]], on=["warehouse", "date"])
    near["next_off"] = np.where(
        near["gap"].between(1, 3), near["next_off_group"].astype(str), "none"
    )
    return out.merge(near[["warehouse", "date", "next_off"]], on=["warehouse", "date"], how="left")


def breakdown(pred: pd.DataFrame, by: str | list[str]) -> pd.DataFrame:
    """Pooled metrics per group."""
    cols = [by] if isinstance(by, str) else list(by)
    rows = []
    for key, grp in pred.groupby(cols, observed=True):
        rows.append({**dict(zip(cols, key, strict=True)), **score(grp)})
    return pd.DataFrame(rows)


def summarize(pred: pd.DataFrame) -> dict[str, float]:
    """Headline numbers for a whole backtest.

    ``wmape_mean`` / ``wmape_std`` give each origin equal weight (stability over time);
    ``wmape_pooled`` pools all rows.
    """
    per_origin = breakdown(pred, "origin")
    pooled = score(pred)
    return {
        "wmape_mean": float(per_origin["wmape"].mean()),
        "wmape_std": float(per_origin["wmape"].std(ddof=0)),
        "wmape_worst": float(per_origin["wmape"].max()),
        "bias_mean": float(per_origin["bias"].mean()),
        "mape_mean": float(per_origin["mape"].mean()),
        "wmape_pooled": pooled["wmape"],
        "bias_pooled": pooled["bias"],
        "n_origins": float(len(per_origin)),
        "n_rows": pooled["n"],
    }
