"""Panel data and the leakage-safe view a model gets at a forecast origin."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
from sqlalchemy import Engine

from forecast_to_floor.data.load import TRAIN_ONLY_FLAGS, TRAIN_ONLY_NUMERIC

KEYS = ["warehouse", "date"]
TRAIN_ONLY_CALENDAR_COLUMNS = [*TRAIN_ONLY_FLAGS, *TRAIN_ONLY_NUMERIC]


@dataclass(frozen=True)
class Panel:
    """All observed history plus the full calendar (train and future)."""

    orders: pd.DataFrame  # warehouse, date, orders, user_activity_1, user_activity_2
    calendar: pd.DataFrame  # warehouse, date, period, holiday flags, train-only columns

    @classmethod
    def from_db(cls, engine: Engine) -> Panel:
        """Load every observed order and the full calendar from ``core``."""
        orders = pd.read_sql("SELECT * FROM core.daily_orders", engine, parse_dates=["date"])
        calendar = pd.read_sql("SELECT * FROM core.calendar", engine, parse_dates=["date"])
        return cls.from_frames(orders, calendar)

    @classmethod
    def from_frames(cls, orders: pd.DataFrame, calendar: pd.DataFrame) -> Panel:
        """Build a panel from in-memory frames (sorted by warehouse and date)."""
        orders = orders.assign(date=pd.to_datetime(orders["date"]))
        calendar = calendar.assign(date=pd.to_datetime(calendar["date"]))
        return cls(
            orders=orders.sort_values(KEYS).reset_index(drop=True),
            calendar=calendar.sort_values(KEYS).reset_index(drop=True),
        )

    def context(self, cutoff: pd.Timestamp, targets: pd.DataFrame) -> ForecastContext:
        """What a model may see when forecasting ``targets`` from ``cutoff``."""
        cutoff = pd.Timestamp(cutoff)
        if (targets["date"] <= cutoff).any():
            raise ValueError("Targets must be strictly after the cutoff")
        calendar = self.calendar.copy()
        after = calendar["date"] > cutoff
        for col in TRAIN_ONLY_CALENDAR_COLUMNS:
            if col in calendar:
                calendar[col] = calendar[col].astype("Float64").mask(after)
        return ForecastContext(
            cutoff=cutoff,
            history=self.orders[self.orders["date"] <= cutoff].reset_index(drop=True),
            calendar=calendar,
            targets=targets[KEYS].sort_values(KEYS).reset_index(drop=True),
        )


@dataclass(frozen=True)
class ForecastContext:
    """Inputs for one forecast: history up to ``cutoff`` and the keys to predict.

    ``calendar`` covers every date, but train-only columns are masked after the cutoff,
    so a model cannot use information that would not have been known at the time.
    """

    cutoff: pd.Timestamp
    history: pd.DataFrame
    calendar: pd.DataFrame
    targets: pd.DataFrame  # warehouse, date

    @property
    def horizon(self) -> pd.Series:
        """Horizon in days (target date minus cutoff) of each target row."""
        return (self.targets["date"] - self.cutoff).dt.days
