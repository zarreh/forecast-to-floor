import pandas as pd
import pytest

from forecast_to_floor.data import load


def _train() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "warehouse": ["Prague_1", "Prague_1", "Munich_1"],
            "date": ["2024-01-01", "2024-01-02", "2024-01-02"],
            "orders": [100.0, 110.0, 50.0],
            "user_activity_1": [1.0, 2.0, 3.0],
            "user_activity_2": [4.0, 5.0, 6.0],
        }
    )


def _calendar(dates: list[str], with_train_only: bool) -> pd.DataFrame:
    n = len(dates)
    frame = pd.DataFrame(
        {
            "warehouse": ["Prague_1"] * n,
            "date": dates,
            "holiday_name": [None] * n,
            "holiday": [0] * n,
            "shops_closed": [0] * n,
            "winter_school_holidays": [1] * n,
            "school_holidays": [0] * n,
        }
    )
    if with_train_only:
        for col in load.TRAIN_ONLY_FLAGS:
            frame[col] = 0
        for col in load.TRAIN_ONLY_NUMERIC:
            frame[col] = 0.0
    return frame


def test_build_warehouse_maps_country_and_span() -> None:
    wh = load.build_warehouse(_train()).set_index("warehouse")
    assert wh.loc["Munich_1", "country"] == "DE"
    assert wh.loc["Prague_1", "n_days"] == 2
    assert str(wh.loc["Prague_1", "first_date"]) == "2024-01-01"


def test_build_warehouse_rejects_unknown_city() -> None:
    train = _train().assign(warehouse="Vienna_1")
    with pytest.raises(ValueError, match="Vienna"):
        load.build_warehouse(train)


def test_build_calendar_leaves_train_only_columns_null_in_future() -> None:
    cal = load.build_calendar(
        _calendar(["2024-01-01"], with_train_only=True),
        _calendar(["2024-01-02"], with_train_only=False),
    )
    future = cal[cal["period"] == "future"]
    assert len(future) == 1
    assert future[load.TRAIN_ONLY_FLAGS + load.TRAIN_ONLY_NUMERIC].isna().all(axis=None)
    assert bool(future["winter_school_holidays"].iloc[0]) is True


def test_build_calendar_rejects_overlapping_periods() -> None:
    with pytest.raises(ValueError, match="duplicate"):
        load.build_calendar(
            _calendar(["2024-01-01"], with_train_only=True),
            _calendar(["2024-01-01"], with_train_only=False),
        )
