# %% [markdown]
# # 02 — Where the final model still fails (Round 5 diagnostics)
#
# Reads the stored backtests of the Round-4 final ensemble (`r4_ensembles:ens_gbm_tft_mean`) and
# breaks the error down for the two known weaknesses: days just before a day off, and
# `Munich_1`. **Tuning origins drive the conclusions**; confirm origins are shown separately for
# context only. Run with `uv run python notebooks/02_weaknesses.py` after `make up`.

# %%
import numpy as np
import pandas as pd

from forecast_to_floor.db.engine import get_engine
from forecast_to_floor.forecast.features.calendar import holiday_group
from forecast_to_floor.forecast.metrics import add_breakdown_columns
from forecast_to_floor.forecast.store import load_predictions

ROUND, SETUP = "r4_ensembles", "ens_gbm_tft_mean"
engine = get_engine()
pred = pd.concat(
    [load_predictions(engine, [SETUP], s, round_name=ROUND) for s in ("tuning", "confirm")],
    ignore_index=True,
)
calendar = pd.read_sql(
    "SELECT warehouse, date, holiday_name, holiday, shops_closed FROM core.calendar",
    engine,
    parse_dates=["date"],
)
pred = add_breakdown_columns(pred, calendar)


def pooled(frame: pd.DataFrame) -> pd.Series:
    err = frame["yhat"] - frame["y"]
    return pd.Series(
        {
            "n": len(frame),
            "wmape": float(np.abs(err).sum() / frame["y"].sum()),
            "bias": float(err.sum() / frame["y"].sum()),
        }
    )


# %% [markdown]
# ## 1. Pre-holiday days: which upcoming day off hurts?
#
# For every target day, describe the **next day off** (holiday or shops closed) within a week:
# its holiday group, whether shops close, and how many days away it is.

# %%
cal = calendar.sort_values(["warehouse", "date"]).reset_index(drop=True)
cal["off"] = cal["holiday"] | cal["shops_closed"]
parts = []
for _, g in cal.groupby("warehouse"):
    g = g.copy()
    off_dates = g["date"].where(g["off"])
    nxt = off_dates.shift(-1)[::-1].ffill()[::-1]
    g["next_off_date"] = nxt
    g["days_to_next_off"] = (nxt - g["date"]).dt.days
    idx = g.set_index("date")
    g["next_off_name"] = nxt.map(idx["holiday_name"])
    g["next_off_closed"] = nxt.map(idx["shops_closed"])
    parts.append(g)
ahead = pd.concat(parts)[
    ["warehouse", "date", "days_to_next_off", "next_off_name", "next_off_closed"]
]
ahead["next_off_group"] = np.asarray(holiday_group(ahead["next_off_name"]))
ahead.loc[ahead["next_off_name"].isna(), "next_off_group"] = "closure_only"

p = pred.merge(ahead, on=["warehouse", "date"], how="left")
pre = p[p["days_to_next_off"].between(1, 3)]
by_group = (
    pre.groupby(["split", "next_off_group", "days_to_next_off"])
    .apply(pooled, include_groups=False)
    .reset_index()
)
by_group[by_group["split"] == "tuning"].sort_values("bias").head(15)

# %%
by_closed = (
    pre.groupby(["split", "next_off_closed", "days_to_next_off"])
    .apply(pooled, include_groups=False)
    .reset_index()
)
by_closed

# %% [markdown]
# ## 2. Munich_1: level error or daily noise?
#
# Split each window's error into a **level** part (the window's mean bias) and the daily
# residual around it. If the level part dominates, the fix is about anchoring the level
# (recency, trend, age), not about calendar features.

# %%
m = p[p["warehouse"] == "Munich_1"].assign(r=lambda d: np.log(d["y"] / d["yhat"]))
level = m.groupby(["split", "origin"])["r"].mean().rename("level_bias")
m = m.join(level, on=["split", "origin"])
m["noise"] = m["r"] - m["level_bias"]
decomp = m.groupby("split").agg(
    level_sd=("level_bias", lambda s: float(s.drop_duplicates().std())),
    noise_sd=("noise", "std"),
)
per_origin = m.groupby(["split", "origin"]).apply(pooled, include_groups=False)
decomp, per_origin

# %%
others = p[p["warehouse"] != "Munich_1"].assign(r=lambda d: np.log(d["y"] / d["yhat"]))
others_level = others.groupby(["split", "origin", "warehouse"])["r"].mean()
pd.DataFrame(
    {
        "munich_level_sd": [float(level.std())],
        "other_warehouses_level_sd": [float(others_level.std())],
    }
)
