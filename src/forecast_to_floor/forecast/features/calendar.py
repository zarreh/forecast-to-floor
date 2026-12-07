"""Known-ahead calendar features for any date (target dates in the future included).

Only columns that exist in the test calendar are used here; train-only columns are off limits.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from dateutil.easter import easter

HOLIDAY_GROUPS: dict[str, str] = {
    "New Years Day": "new_year",
    "Good Friday": "easter",
    "Easter Monday": "easter",
    "Whit sunday": "whitsun",
    "Whit monday": "whitsun",
    "Ascension day": "ascension",
    "Corpus Christi": "corpus_christi",
    "Labour Day": "labour_day",
    "International womens day": "womens_day",
    "Christmas Eve": "christmas_eve",
    "1st Christmas Day": "christmas",
    "2nd Christmas Day": "christmas",
    "Christmas Holiday": "christmas",
}
HOLIDAY_GROUP_CATEGORIES = ["none", "national", *sorted(set(HOLIDAY_GROUPS.values()))]
KNOWN_AHEAD_FLAGS = ["holiday", "shops_closed", "winter_school_holidays", "school_holidays"]
NEAR_DAYS_CAP = 8


def holiday_group(names: pd.Series) -> pd.Categorical[str]:
    groups = names.map(HOLIDAY_GROUPS).where(names.notna(), "none").fillna("national")
    return pd.Categorical(groups, categories=HOLIDAY_GROUP_CATEGORIES)


def _days_until(flag: pd.Series, dates: pd.Series) -> pd.Series:
    """Days from each date until the next date (strictly after) where ``flag`` is true."""
    nxt = dates.where(flag).shift(-1).bfill()
    return (nxt - dates).dt.days.clip(upper=NEAR_DAYS_CAP).fillna(NEAR_DAYS_CAP)


def _days_since(flag: pd.Series, dates: pd.Series) -> pd.Series:
    """Days since the previous date (strictly before) where ``flag`` is true."""
    prv = dates.where(flag).shift(1).ffill()
    return (dates - prv).dt.days.clip(upper=NEAR_DAYS_CAP).fillna(NEAR_DAYS_CAP)


def _near_off_days(off: pd.Series, dates: pd.Series) -> pd.DataFrame:
    rev = off[::-1].astype(float)
    return pd.DataFrame(
        {
            "days_to_next_off": _days_until(off, dates),
            "days_since_prev_off": _days_since(off, dates),
            "off_next1": off.shift(-1, fill_value=False).astype(float),
            "off_prev1": off.shift(1, fill_value=False).astype(float),
            "off_next3": rev.rolling(3, min_periods=1).sum().shift(1, fill_value=0.0)[::-1],
            "off_prev3": off.astype(float).rolling(3, min_periods=1).sum().shift(1, fill_value=0.0),
        }
    )


def _distance_to_anchor(dates: pd.Series, anchors: pd.Series, lo: int, hi: int) -> pd.Series:
    diff = (dates - anchors).dt.days
    return diff.where(diff.between(lo, hi)).astype(float)


def calendar_features(calendar: pd.DataFrame) -> pd.DataFrame:
    """One row per (warehouse, date) with calendar and holiday features.

    Each warehouse's calendar must be a contiguous run of dates.
    """
    cal = (
        calendar[["warehouse", "date", "holiday_name", *KNOWN_AHEAD_FLAGS]]
        .sort_values(["warehouse", "date"])
        .reset_index(drop=True)
    )
    d = cal["date"]
    out = pd.DataFrame({"warehouse": cal["warehouse"], "date": d})

    out["dow"] = d.dt.day_of_week
    out["dom"] = d.dt.day
    out["month"] = d.dt.month
    out["week_of_year"] = d.dt.isocalendar().week.astype(int).to_numpy()
    out["days_to_month_end"] = d.dt.days_in_month - d.dt.day
    doy = d.dt.day_of_year.to_numpy()
    for k in (1, 2, 3):
        out[f"year_sin{k}"] = np.sin(2 * np.pi * k * doy / 365.25)
        out[f"year_cos{k}"] = np.cos(2 * np.pi * k * doy / 365.25)

    for col in KNOWN_AHEAD_FLAGS:
        out[col] = cal[col].astype(float)
    out["holiday_group"] = holiday_group(cal["holiday_name"])

    off = cal["holiday"].astype(bool) | cal["shops_closed"].astype(bool)
    near = pd.concat(
        [
            _near_off_days(off.loc[idx], d.loc[idx])
            for idx in cal.groupby("warehouse").groups.values()
        ]
    ).sort_index()
    out = pd.concat([out, near], axis=1)

    years = d.dt.year
    easter_by_year = {y: pd.Timestamp(easter(int(y))) for y in years.unique()}
    out["days_from_easter"] = _distance_to_anchor(d, years.map(easter_by_year), -14, 14)
    xmas_eve = pd.to_datetime(years.astype(str) + "-12-24")
    out["days_from_xmas_eve"] = _distance_to_anchor(d, xmas_eve, -21, 7)
    return out
