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


AHEAD_GROUP_CATEGORIES = ["none", "closure_only", *HOLIDAY_GROUP_CATEGORIES[1:]]
AHEAD_DAYS = 7
EVENT_WINDOW = (-7, 3)  # target dates from 7 days before to 3 days after a named holiday
EVENT_ANCHOR_DAYS = 8  # last year's level is read this many days before the holiday
YEAR_LO, YEAR_HI = 330, 400  # a holiday's previous occurrence lies this many days earlier


def _pick(positions: np.ndarray, idx: np.ndarray, valid: np.ndarray) -> np.ndarray:
    """``positions[idx]`` where ``valid``, else -1 (safe when ``positions`` is empty)."""
    if len(positions) == 0:
        return np.full(len(idx), -1)
    return np.where(valid, positions[np.minimum(idx, len(positions) - 1)], -1)


def _ahead_one(cal: pd.DataFrame) -> pd.DataFrame:
    """Next-day-off descriptors for one warehouse's contiguous calendar."""
    d = cal["date"].reset_index(drop=True)
    names = cal["holiday_name"].reset_index(drop=True)
    off = (cal["holiday"].astype(bool) | cal["shops_closed"].astype(bool)).reset_index(drop=True)
    closed = cal["shops_closed"].astype(bool).reset_index(drop=True)
    n = len(d)
    pos = np.arange(n)
    off_pos = np.flatnonzero(off.to_numpy())
    closed_pos = np.flatnonzero(closed.to_numpy())

    nxt = np.searchsorted(off_pos, pos, side="right")
    has = nxt < len(off_pos)
    nxt_pos = _pick(off_pos, nxt, has)
    gap = np.where(has, nxt_pos - pos, 99)
    near = has & (gap <= AHEAD_DAYS)

    groups = np.asarray(holiday_group(names).astype(str))
    # A run of consecutive days off takes the group of the first named holiday in it, so the
    # unnamed weekend inside Easter is labelled "easter", not a bare closure.
    off_arr = off.to_numpy()
    run_group = groups.copy()
    i = 0
    while i < n:
        if not off_arr[i]:
            i += 1
            continue
        j = i
        while j < n and off_arr[j]:
            j += 1
        named = [g for g in groups[i:j] if g != "none"]
        run_group[i:j] = named[0] if named else "none"
        i = j
    group = np.where(near, run_group[np.maximum(nxt_pos, 0)], "none")
    group = np.where(near & (group == "none"), "closure_only", group)
    next_closed = np.where(near, closed.to_numpy()[np.maximum(nxt_pos, 0)], False)

    nc = np.searchsorted(closed_pos, pos, side="right")
    has_c = nc < len(closed_pos)
    gap_c = np.where(has_c, _pick(closed_pos, nc, has_c) - pos, 99)

    # Length of the run of consecutive days off that starts at the next day off.
    run = np.zeros(n, dtype=float)
    run_len_at = np.zeros(n + 1, dtype=float)
    for i in range(n - 1, -1, -1):
        run_len_at[i] = run_len_at[i + 1] + 1 if off_arr[i] else 0
    run[near] = run_len_at[nxt_pos[near]]

    return pd.DataFrame(
        {
            "next_off_group": group,
            "next_off_closed": next_closed.astype(float),
            "days_to_next_closed": np.minimum(gap_c, NEAR_DAYS_CAP).astype(float),
            "off_run_ahead": run,
        }
    )


def _event_alignment_one(cal: pd.DataFrame) -> pd.DataFrame:
    """For each date near a named holiday, the same offset from that holiday one year earlier.

    Returns ``event_ly_date`` (the aligned date last year) and ``event_ly_anchor`` (the day whose
    level normalises it); both NaT when the date is not near a holiday or the holiday has no
    previous occurrence in the calendar.
    """
    d = cal["date"].reset_index(drop=True)
    occ = cal.loc[cal["holiday_name"].notna(), ["holiday_name", "date"]]
    ly_date = np.full(len(d), np.datetime64("NaT", "ns"), dtype="datetime64[ns]")
    ly_anchor = ly_date.copy()
    if occ.empty:
        return pd.DataFrame({"event_ly_date": ly_date, "event_ly_anchor": ly_anchor})
    occ_dates = occ["date"].to_numpy()
    occ_names = occ["holiday_name"].to_numpy()
    lo, hi = EVENT_WINDOW
    offsets = (d.to_numpy()[:, None] - occ_dates[None, :]).astype("timedelta64[D]").astype(int)
    in_window = (offsets >= lo) & (offsets <= hi)
    # Nearest holiday; on ties prefer the one still ahead (offset <= 0).
    score = np.where(in_window, np.abs(offsets) * 2 + (offsets > 0), 10_000)
    best = score.argmin(axis=1)
    has = in_window[np.arange(len(d)), best]
    by_name: dict[str, np.ndarray] = {}
    for name in np.unique(occ_names):
        by_name[str(name)] = np.sort(occ_dates[occ_names == name])
    for i in np.flatnonzero(has):
        name, hol = str(occ_names[best[i]]), occ_dates[best[i]]
        prev = by_name[name]
        gaps = (hol - prev).astype("timedelta64[D]").astype(int)
        cand = prev[(gaps >= YEAR_LO) & (gaps <= YEAR_HI)]
        if len(cand) == 0:
            continue
        offset = np.timedelta64(int(offsets[i, best[i]]), "D")
        ly_date[i] = cand[-1] + offset
        ly_anchor[i] = cand[-1] - np.timedelta64(EVENT_ANCHOR_DAYS, "D")
    return pd.DataFrame({"event_ly_date": ly_date, "event_ly_anchor": ly_anchor})


def holiday_ahead_features(calendar: pd.DataFrame) -> pd.DataFrame:
    """Known-ahead descriptors of the *upcoming* day off, plus last-year event alignment.

    One row per (warehouse, date): ``next_off_group`` (holiday group of the next day off
    within a week, ``closure_only`` for a closure without a named holiday, ``none`` if no day
    off is near), ``next_off_closed``, ``days_to_next_closed``, ``off_run_ahead`` (consecutive
    days off starting at the next one), and the dates ``event_ly_date``/``event_ly_anchor``
    used to read the same holiday's effect one year earlier from history.
    """
    cal = (
        calendar[["warehouse", "date", "holiday_name", "holiday", "shops_closed"]]
        .sort_values(["warehouse", "date"])
        .reset_index(drop=True)
    )
    parts = []
    for _, idx in cal.groupby("warehouse").groups.items():
        g = cal.loc[idx]
        part = pd.concat([_ahead_one(g), _event_alignment_one(g)], axis=1)
        part.index = idx
        parts.append(part)
    out = pd.concat([cal[["warehouse", "date"]], pd.concat(parts).sort_index()], axis=1)
    out["next_off_group"] = pd.Categorical(out["next_off_group"], categories=AHEAD_GROUP_CATEGORIES)
    return out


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
