"""Load the raw competition CSVs into Postgres.

``raw.*``  receives the CSVs exactly as downloaded (replaced on every load).
``core.*`` receives typed, curated tables built by the pure ``build_*`` functions below.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from sqlalchemy import Engine, text

RAW_FILES = ("train", "test", "train_calendar", "test_calendar", "solution_example")

COUNTRY_BY_CITY = {
    "Prague": "CZ",
    "Brno": "CZ",
    "Budapest": "HU",
    "Munich": "DE",
    "Frankfurt": "DE",
}

KNOWN_AHEAD_FLAGS = ["holiday", "shops_closed", "winter_school_holidays", "school_holidays"]
TRAIN_ONLY_FLAGS = [
    "shutdown",
    "mini_shutdown",
    "warehouse_limited",
    "blackout",
    "frankfurt_shutdown",
]
TRAIN_ONLY_NUMERIC = ["mov_change", "precipitation", "snow"]

# Delete order respects foreign keys (children first).
CORE_TABLES = ("forecast_target", "daily_orders", "calendar", "warehouse")


@dataclass(frozen=True)
class CoreTables:
    warehouse: pd.DataFrame
    calendar: pd.DataFrame
    daily_orders: pd.DataFrame
    forecast_target: pd.DataFrame


def read_raw(raw_dir: Path) -> dict[str, pd.DataFrame]:
    return {name: pd.read_csv(raw_dir / f"{name}.csv") for name in RAW_FILES}


def build_warehouse(train: pd.DataFrame) -> pd.DataFrame:
    dates = pd.to_datetime(train["date"])
    out = (
        train.assign(date=dates)
        .groupby("warehouse")["date"]
        .agg(first_date="min", last_date="max", n_days="count")
        .reset_index()
    )
    out["city"] = out["warehouse"].str.split("_").str[0]
    unknown = set(out["city"]) - set(COUNTRY_BY_CITY)
    if unknown:
        raise ValueError(f"No country mapping for cities: {sorted(unknown)}")
    out["country"] = out["city"].map(COUNTRY_BY_CITY)
    out["first_date"] = out["first_date"].dt.date
    out["last_date"] = out["last_date"].dt.date
    return out[["warehouse", "city", "country", "first_date", "last_date", "n_days"]]


def build_calendar(train_calendar: pd.DataFrame, test_calendar: pd.DataFrame) -> pd.DataFrame:
    train_cal = train_calendar.assign(period="train")
    future_cal = test_calendar.assign(period="future")
    cal = pd.concat([train_cal, future_cal], ignore_index=True)
    if cal.duplicated(["warehouse", "date"]).any():
        raise ValueError("Calendar has duplicate (warehouse, date) rows across train and test")
    cal["date"] = pd.to_datetime(cal["date"]).dt.date
    for col in KNOWN_AHEAD_FLAGS:
        cal[col] = cal[col].astype(bool)
    for col in TRAIN_ONLY_FLAGS:
        cal[col] = cal[col].map({1: True, 0: False}).astype("boolean")
    cols = [
        "warehouse",
        "date",
        "period",
        "holiday_name",
        *KNOWN_AHEAD_FLAGS,
        *TRAIN_ONLY_FLAGS,
        *TRAIN_ONLY_NUMERIC,
    ]
    return cal[cols].sort_values(["warehouse", "date"]).reset_index(drop=True)


def build_daily_orders(train: pd.DataFrame) -> pd.DataFrame:
    out = train[["warehouse", "date", "orders", "user_activity_1", "user_activity_2"]].copy()
    out["date"] = pd.to_datetime(out["date"]).dt.date
    return out.sort_values(["warehouse", "date"]).reset_index(drop=True)


def build_forecast_target(test: pd.DataFrame) -> pd.DataFrame:
    out = test[["id", "warehouse", "date"]].copy()
    out["date"] = pd.to_datetime(out["date"]).dt.date
    return out.sort_values(["warehouse", "date"]).reset_index(drop=True)


def build_core(raw: dict[str, pd.DataFrame]) -> CoreTables:
    return CoreTables(
        warehouse=build_warehouse(raw["train"]),
        calendar=build_calendar(raw["train_calendar"], raw["test_calendar"]),
        daily_orders=build_daily_orders(raw["train"]),
        forecast_target=build_forecast_target(raw["test"]),
    )


def load(engine: Engine, raw_dir: Path) -> dict[str, int]:
    """Replace ``raw`` and ``core`` contents in one transaction. Returns row counts."""
    raw = read_raw(raw_dir)
    core = build_core(raw)
    counts: dict[str, int] = {}
    with engine.begin() as conn:
        for name, frame in raw.items():
            frame.to_sql(name, conn, schema="raw", if_exists="replace", index=False)
            counts[f"raw.{name}"] = len(frame)
        for table in CORE_TABLES:
            conn.execute(text(f"DELETE FROM core.{table}"))
        for table in reversed(CORE_TABLES):
            frame = getattr(core, table)
            frame.to_sql(
                table, conn, schema="core", if_exists="append", index=False, chunksize=5000
            )
            counts[f"core.{table}"] = len(frame)
    return counts
