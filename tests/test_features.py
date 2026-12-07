import numpy as np
import pandas as pd
import pytest

from forecast_to_floor.forecast.features.builder import FeatureBuilder, FeatureConfig
from forecast_to_floor.forecast.features.calendar import calendar_features
from forecast_to_floor.forecast.panel import Panel


def _ctx(panel: Panel, cutoff: str, wh: str = "Old_1", days: int = 61):
    c = pd.Timestamp(cutoff)
    dates = pd.date_range(c + pd.Timedelta(days=1), periods=days)
    return panel.context(c, pd.DataFrame({"warehouse": wh, "date": dates}))


def test_calendar_distance_features() -> None:
    dates = pd.date_range("2024-03-25", "2024-04-05")  # Easter Sunday 2024-03-31
    cal = pd.DataFrame(
        {
            "warehouse": "W",
            "date": dates,
            "holiday_name": None,
            "holiday": dates == pd.Timestamp("2024-04-01"),
            "shops_closed": False,
            "winter_school_holidays": False,
            "school_holidays": False,
        }
    )
    f = calendar_features(cal).set_index("date")
    assert f.loc["2024-03-31", "days_from_easter"] == 0
    assert f.loc["2024-03-25", "days_from_easter"] == -6
    assert f.loc["2024-03-30", "days_to_next_off"] == 2
    assert f.loc["2024-03-31", "off_next1"] == 1
    assert f.loc["2024-04-03", "days_since_prev_off"] == 2
    assert f.loc["2024-03-29", "off_next3"] == 1
    assert np.isnan(f.loc["2024-03-29", "days_from_xmas_eve"])


def test_training_rows_only_use_data_up_to_their_own_origin(panel: Panel) -> None:
    """A training row built at sub-origin o must equal a prediction made with cutoff o."""
    cfg = FeatureConfig(horizon_days=28, origin_stride=5)
    builder = FeatureBuilder(cfg)
    train, _ = builder.build(_ctx(panel, "2023-10-31"))
    sub_origin = train.keys["origin"].iloc[len(train.keys) // 2]
    rows = (train.keys["origin"] == sub_origin) & (train.keys["warehouse"] == "Old_1")
    expected = train.X[rows].reset_index(drop=True)

    targets = train.keys.loc[rows, ["warehouse", "date"]].reset_index(drop=True)
    _, pred = builder.build(panel.context(sub_origin, targets))
    pd.testing.assert_frame_equal(pred.X, expected)
    np.testing.assert_allclose(pred.level, train.level[rows.to_numpy()])


def test_training_targets_are_observed_and_before_cutoff(panel: Panel) -> None:
    train, pred = FeatureBuilder().build(_ctx(panel, "2023-10-31"))
    assert train.keys["date"].max() <= pd.Timestamp("2023-10-31")
    assert (train.keys["date"] > train.keys["origin"]).all()
    assert train.keys["horizon"].between(1, 61).all()
    assert np.isfinite(train.y).all()
    assert len(pred.X) == 61
    assert (pred.keys["origin"] == pd.Timestamp("2023-10-31")).all()


@pytest.mark.parametrize("mode", ["ratio", "log_ratio", "raw", "log"])
def test_target_transform_round_trips(panel: Panel, mode: str) -> None:
    builder = FeatureBuilder(FeatureConfig(target=mode))
    train, _ = builder.build(_ctx(panel, "2023-10-31"))
    actual = panel.orders.set_index(["warehouse", "date"])["orders"]
    expected = actual.reindex(pd.MultiIndex.from_frame(train.keys[["warehouse", "date"]]))
    np.testing.assert_allclose(builder.inverse(train.y, train.level), expected.to_numpy())


def test_feature_groups_can_be_switched_off(panel: Panel) -> None:
    builder = FeatureBuilder(FeatureConfig(groups=("calendar", "static")))
    train, _ = builder.build(_ctx(panel, "2023-10-31"))
    assert "sdow4_ratio" not in train.X
    assert {"dow", "warehouse", "horizon"} <= set(train.X.columns)
    assert train.categorical == ["warehouse", "country"]


def test_recency_weights_decay_with_age(panel: Panel) -> None:
    builder = FeatureBuilder(FeatureConfig(recency_halflife_days=30))
    train, _ = builder.build(_ctx(panel, "2023-10-31"))
    newest = train.keys["date"] == train.keys["date"].max()
    month_old = train.keys["date"] == pd.Timestamp("2023-10-01")
    assert train.weight[newest.to_numpy()].max() == pytest.approx(1.0)
    assert train.weight[month_old.to_numpy()].max() == pytest.approx(0.5)
