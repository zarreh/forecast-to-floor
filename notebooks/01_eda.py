# %% [markdown]
# # 01 — Exploratory data analysis
#
# Reproducible EDA over `core.*` tables (run `make up db` first). Run as a script or open in
# Jupyter with jupytext: `uv run jupytext --to ipynb notebooks/01_eda.py`.
# Figures are written to `docs/assets/eda/` and summarised in `docs/data/eda.md`.

# %%
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from forecast_to_floor.db.engine import get_engine
from forecast_to_floor.settings import PROJECT_ROOT

FIG_DIR = PROJECT_ROOT / "docs" / "assets" / "eda"
FIG_DIR.mkdir(parents=True, exist_ok=True)
sns.set_theme(style="whitegrid", context="notebook")
engine = get_engine()


def save(fig: plt.Figure, name: str) -> Path:
    path = FIG_DIR / f"{name}.png"
    fig.savefig(path, dpi=110, bbox_inches="tight")
    plt.close(fig)
    return path


# %%
orders = pd.read_sql("SELECT * FROM core.daily_orders", engine, parse_dates=["date"])
calendar = pd.read_sql("SELECT * FROM core.calendar", engine, parse_dates=["date"])
df = orders.merge(calendar, on=["warehouse", "date"], how="left").sort_values(["warehouse", "date"])
order = df.groupby("warehouse")["orders"].mean().sort_values(ascending=False).index.tolist()
df.head()

# %% [markdown]
# ## 1. Levels and growth

# %%
weekly = df.set_index("date").groupby("warehouse")["orders"].resample("W").mean().reset_index()
fig, ax = plt.subplots(figsize=(12, 5))
sns.lineplot(data=weekly, x="date", y="orders", hue="warehouse", hue_order=order, ax=ax)
ax.set(title="Weekly mean of daily orders", xlabel="", ylabel="orders / day")
save(fig, "levels")

yearly = df.assign(year=df["date"].dt.year).pivot_table(
    index="warehouse", columns="year", values="orders", aggfunc="mean"
)
yoy = yearly.pct_change(axis=1).round(3)
yoy

# %% [markdown]
# ## 2. Weekly profile

# %%
df["dow"] = df["date"].dt.day_of_week
dow_index = (
    df.groupby(["warehouse", "dow"])["orders"].mean() / df.groupby("warehouse")["orders"].mean()
)
dow_index = dow_index.unstack().reindex(order)
dow_index.columns = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
fig, ax = plt.subplots(figsize=(8, 4))
sns.heatmap(dow_index, annot=True, fmt=".2f", cmap="RdBu_r", center=1, ax=ax)
ax.set(title="Day-of-week index (mean = 1)", ylabel="")
save(fig, "dow_index")

# %% [markdown]
# Munich and Frankfurt are closed on Sundays. Munich opened on only three Sundays (July 2023),
# at low volume, which is why its Sunday index is low:

# %%
df[(df["warehouse"].isin(["Munich_1", "Frankfurt_1"])) & (df["dow"] == 6)][
    ["warehouse", "date", "orders"]
]

# %% [markdown]
# ## 3. Missing days (closures)

# %%
gaps = []
for wh, g in df.groupby("warehouse"):
    full = pd.date_range(g["date"].min(), g["date"].max())
    missing = full.difference(g["date"])
    gaps.append(
        {
            "warehouse": wh,
            "missing_days": len(missing),
            "missing_sundays": int((missing.day_of_week == 6).sum()),
            "missing_dec25": int(((missing.month == 12) & (missing.day == 25)).sum()),
        }
    )
pd.DataFrame(gaps).set_index("warehouse").reindex(order)

# %% [markdown]
# ## 4. Holiday and event effects
#
# Ratio of orders to a centred 28-day rolling median, which isolates the day's effect from
# trend and seasonality.

# %%
df["ratio"] = df["orders"] / df.groupby("warehouse")["orders"].transform(
    lambda s: s.rolling(28, center=True, min_periods=7).median()
)
grp = df.groupby("warehouse")
df["day_before_holiday"] = grp["holiday"].shift(-1).fillna(False).astype(bool)
df["day_after_holiday"] = grp["holiday"].shift(1).fillna(False).astype(bool)
df["day_before_closed"] = grp["shops_closed"].shift(-1).fillna(False).astype(bool)
flags = [
    "holiday",
    "shops_closed",
    "day_before_holiday",
    "day_after_holiday",
    "day_before_closed",
    "school_holidays",
    "winter_school_holidays",
    "blackout",
    "mini_shutdown",
]
effects = pd.DataFrame(
    {f: df.loc[df[f].fillna(False).astype(bool), "ratio"].agg(["count", "mean"]) for f in flags}
).T.round(3)
effects

# %%
dec = df[(df["date"].dt.month == 12) & (df["date"].dt.day >= 15)].assign(
    day=lambda d: d["date"].dt.day, year=lambda d: d["date"].dt.year
)
fig, ax = plt.subplots(figsize=(10, 4))
sns.lineplot(data=dec, x="day", y="ratio", hue="year", errorbar=None, ax=ax, palette="viridis")
ax.axhline(1, color="grey", lw=0.8)
ax.set(title="Christmas run-up: orders vs 28-day median (all warehouses)", xlabel="December")
save(fig, "christmas")

# %% [markdown]
# ## 5. Outliers
#
# Days more than 40% below or 50% above the local median.

# %%
is_outlier = (df["ratio"] < 0.6) | (df["ratio"] > 1.5)
outliers = df.loc[is_outlier, ["warehouse", "date", "orders", "ratio", "holiday_name"]]
outliers

# %% [markdown]
# ## 6. Signals that are only observed in train
#
# `user_activity_*` correlates strongly with orders on the same day. It is not available in the
# test period, so it can only enter as a lagged value at the forecast origin.

# %%
corr = (
    df.groupby("warehouse")[["orders", "user_activity_1", "user_activity_2"]]
    .corr()
    .xs("orders", level=1)[["user_activity_1", "user_activity_2"]]
)
corr.round(2)

# %% [markdown]
# ## 7. What the test window contains

# %%
test_window = calendar[(calendar["period"] == "future") & (calendar["date"] <= "2024-05-15")]
test_window[test_window["holiday"] | test_window["shops_closed"]].pivot_table(
    index="date", columns="warehouse", values="holiday_name", aggfunc="first"
)
