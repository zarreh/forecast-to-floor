import numpy as np
import pandas as pd
import pytest

from forecast_to_floor.data.load import TRAIN_ONLY_FLAGS, TRAIN_ONLY_NUMERIC
from forecast_to_floor.forecast.panel import Panel

LAST_TRAIN_DAY = pd.Timestamp("2023-12-31")


def make_panel(seed: int = 0) -> Panel:
    """Two warehouses with trend + weekly pattern; 'Young_1' starts late."""
    rng = np.random.default_rng(seed)
    cal_dates = pd.date_range("2022-01-01", "2024-03-31")
    frames, cals = [], []
    for wh, start, level in [("Old_1", "2022-01-01", 1000.0), ("Young_1", "2023-10-01", 300.0)]:
        dates = pd.date_range(start, LAST_TRAIN_DAY)
        t = np.arange(len(dates))
        weekly = 1 + 0.1 * (dates.day_of_week == 4)
        orders = level * (1 + 0.0005 * t) * weekly * rng.normal(1, 0.02, len(dates))
        frames.append(
            pd.DataFrame(
                {
                    "warehouse": wh,
                    "date": dates,
                    "orders": orders,
                    "user_activity_1": rng.normal(100, 5, len(dates)),
                    "user_activity_2": orders * 4,
                }
            )
        )
        cal = pd.DataFrame(
            {
                "warehouse": wh,
                "date": cal_dates,
                "period": np.where(cal_dates <= LAST_TRAIN_DAY, "train", "future"),
                "holiday_name": np.where(
                    (cal_dates.month == 12) & (cal_dates.day == 26), "2nd Christmas Day", None
                ),
                "holiday": (cal_dates.month == 12) & (cal_dates.day == 26),
                "shops_closed": False,
                "winter_school_holidays": False,
                "school_holidays": False,
            }
        )
        for col in TRAIN_ONLY_FLAGS:
            cal[col] = False
        for col in TRAIN_ONLY_NUMERIC:
            cal[col] = 1.0
        cals.append(cal)
    return Panel.from_frames(pd.concat(frames), pd.concat(cals))


@pytest.fixture
def panel() -> Panel:
    return make_panel()
