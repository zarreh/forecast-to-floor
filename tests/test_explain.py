import numpy as np
import pandas as pd
import pytest

from forecast_to_floor.forecast.explain import (
    FAMILIES,
    MemberExplanation,
    blend_label,
    combine,
    explain_member,
    feature_family,
    format_value,
    log_mean,
    reading,
    to_orders,
    waterfall,
)
from forecast_to_floor.forecast.features.builder import GROUP_COLUMNS, FeatureConfig
from forecast_to_floor.forecast.models import ModelSpec, build_factory
from forecast_to_floor.forecast.models.gbm import GBMForecaster
from forecast_to_floor.forecast.panel import Panel

CUTOFF = pd.Timestamp("2023-12-03")
FEATURES = FeatureConfig(
    horizon_days=28,
    origin_stride=7,
    target="log_ratio",
    groups=("calendar", "holiday", "history", "yoy", "user_activity", "static", "young"),
)


def _fit(panel: Panel, engine: str, **params: object) -> GBMForecaster:
    spec = ModelSpec(
        type=engine, params={"n_estimators": 40, "n_jobs": 2, **params}, features=FEATURES
    )
    model = build_factory(spec)()
    assert isinstance(model, GBMForecaster)
    dates = pd.date_range(CUTOFF + pd.Timedelta(days=1), periods=21)
    targets = pd.concat(pd.DataFrame({"warehouse": w, "date": dates}) for w in ["Old_1", "Young_1"])
    model.fit_predict(panel.context(CUTOFF, targets))
    return model


@pytest.mark.parametrize("engine", ["lightgbm", "xgboost"])
def test_member_explanation_adds_up_to_its_forecast(panel: Panel, engine: str) -> None:
    model = _fit(panel, engine)
    assert model.pred_ is not None
    out = explain_member(model)
    assert out.max_error < 1e-4
    total = out.level + out.baseline + out.contributions.sum(axis=1).to_numpy()
    np.testing.assert_allclose(total, out.yhat, rtol=1e-12)
    assert list(out.contributions.columns) == list(model.pred_.X.columns)
    assert {"warehouse", "holiday_group"} <= set(
        model.pred_.X.columns
    )  # categoricals explained too


def test_young_rows_use_the_young_model(panel: Panel) -> None:
    model = _fit(panel, "lightgbm", separate_young_days=200)
    assert model.young_rows_ is not None and model.young_rows_.any()
    out = explain_member(model)
    np.testing.assert_allclose(
        out.level + out.baseline + out.contributions.sum(axis=1).to_numpy(), out.yhat, rtol=1e-12
    )


def test_refitting_reproduces_the_forecast(panel: Panel) -> None:
    first, second = _fit(panel, "xgboost"), _fit(panel, "xgboost")
    assert first.raw_ is not None and second.raw_ is not None
    np.testing.assert_array_equal(first.raw_, second.raw_)


def test_log_mean() -> None:
    a, b = np.array([120.0, 80.0, 100.0]), np.array([100.0, 100.0, 100.0])
    out = log_mean(a, b)
    assert out[2] == 100.0
    np.testing.assert_allclose(out[:2], (a[:2] - b[:2]) / np.log(a[:2] / b[:2]))
    np.testing.assert_allclose(log_mean(b, a), out)
    assert (out[:2] > np.minimum(a, b)[:2]).all() and (out[:2] < np.maximum(a, b)[:2]).all()


def test_log_ratio_split_is_exact_and_keeps_signs() -> None:
    rng = np.random.default_rng(0)
    phi = rng.normal(0, 0.05, (50, 6))
    expected, level = 0.02, rng.uniform(500, 5000, 50)
    yhat = level * np.exp(expected + phi.sum(axis=1))
    baseline, parts = to_orders(phi, yhat, level, "log_ratio")
    np.testing.assert_allclose(baseline + parts.sum(axis=1), yhat - level, atol=1e-9)
    np.testing.assert_allclose(baseline, expected * log_mean(yhat, level))
    assert (np.sign(parts) == np.sign(phi)).all()


def test_ratio_and_flat_forecasts() -> None:
    phi, level = np.array([[0.1, -0.05]]), np.array([1000.0])
    baseline, parts = to_orders(phi, np.array([1050.0]), level, "ratio")
    np.testing.assert_allclose(parts, [[100.0, -50.0]])
    assert baseline[0] == pytest.approx(0.0)
    # A forecast equal to the level (log ratio 0) still splits without dividing by zero.
    baseline, parts = to_orders(np.array([[0.1, -0.1]]), level, level, "log_ratio")
    np.testing.assert_allclose(parts, [[100.0, -100.0]])
    assert baseline[0] == pytest.approx(0.0)


def test_every_feature_has_a_family() -> None:
    columns = {"horizon", *(c for cols in GROUP_COLUMNS.values() for c in cols)}
    assert {feature_family(c) for c in columns} == set(FAMILIES)
    with pytest.raises(KeyError):
        feature_family("not_a_feature")


def test_values_read_like_the_calendar() -> None:
    assert format_value("dow", 0.0) == "Mon"
    assert format_value("month", 4) == "Apr"
    assert format_value("holiday", 1.0) == "yes"
    assert format_value("sdow4_ratio", 1.034567) == "1.035"
    assert format_value("days_to_next_off", 3.0) == "3"
    assert format_value("holiday_group", "easter") == "easter"
    assert format_value("yoy_ratio", np.nan) is None


def _member(
    yhat: list[float], baseline: list[float], parts: dict[str, list[float]]
) -> MemberExplanation:
    keys = pd.DataFrame(
        {"warehouse": ["A", "A"], "date": pd.to_datetime(["2024-04-01", "2024-04-02"])}
    )
    level = np.array([100.0, 100.0])
    return MemberExplanation(
        keys=keys,
        level=level,
        yhat=np.array(yhat),
        baseline=np.array(baseline),
        contributions=pd.DataFrame(parts),
        inputs=pd.DataFrame({k: [1.0, 2.0] for k in parts}),
        max_error=1e-7,
    )


def test_combine_reconciles_with_the_final_forecast() -> None:
    lgbm = _member(
        [110.0, 90.0],
        [2.0, -1.0],
        {"dow": [2.0, -4.0], "holiday": [3.0, -5.0], "warehouse": [3.0, 0.0]},
    )
    xgb = _member(
        [120.0, 80.0],
        [1.0, 0.0],
        {"dow": [6.0, -10.0], "wh_age_days": [10.0, -10.0], "warehouse": [3.0, 0.0]},
    )
    final = pd.DataFrame(
        {
            "warehouse": "A",
            "date": pd.to_datetime(["2024-04-01", "2024-04-02"]),
            "yhat": [118.0, 86.0],
        }
    )
    out = combine([(lgbm, 1.0), (xgb, 1.0)], final, total_weight=3.0)
    rows = out.rows.set_index("date")
    np.testing.assert_allclose(rows["trees_yhat"], [115.0, 85.0])
    np.testing.assert_allclose(rows["blend"], [3.0, 1.0])
    parts = out.contributions.groupby("date")["contribution"].sum()
    np.testing.assert_allclose(
        rows["level"] + rows["baseline"] + parts + rows["blend"], rows["yhat"]
    )
    # A feature one member doesn't have counts as zero for it.
    age = out.contributions.query("feature == 'wh_age_days'")["contribution"].to_numpy()
    np.testing.assert_allclose(age, [5.0, -5.0])
    assert out.tree_share == pytest.approx(2 / 3)
    assert set(out.contributions["family"]) == {
        "Calendar",
        "Holidays & closures",
        "Trend & age",
        "Warehouse",
    }
    assert set(out.contributions["warehouse"]) == {"A"}
    assert out.contributions.query("feature == 'holiday'")["value"].tolist() == ["yes", "yes"]


def test_combine_needs_the_final_rows() -> None:
    member = _member([110.0, 90.0], [0.0, 0.0], {"dow": [10.0, -10.0]})
    final = pd.DataFrame(
        {"warehouse": ["A"], "date": pd.to_datetime(["2024-04-01"]), "yhat": [110.0]}
    )
    with pytest.raises(ValueError, match="missing rows"):
        combine([(member, 1.0)], final, total_weight=1.0)


def test_blend_label() -> None:
    assert blend_label(["tft", "tft"]) == "TFT"
    assert blend_label(["tft", "prophet"]) == "TFT + Prophet"
    assert blend_label([]) == ""


def test_waterfall_adds_up_in_whole_orders_and_folds_small_families() -> None:
    families = {"Calendar": -489.4, "Holidays & closures": -734.3, "Horizon": -18.2, "User": 29.4}
    steps = waterfall(10135.4, 129.2, families, 413.3, 8828.4, "TFT")
    names = [s["step"] for s in steps]
    assert names[0] == "Recent level" and names[-1] == "Final forecast"
    assert names[1:4] == ["Model baseline", "Holidays & closures", "Calendar"]
    assert "Other features" in names and "Horizon" not in names and names[-2] == "TFT blend"
    assert steps[0]["orders"] + sum(s["orders"] for s in steps[1:-1]) == steps[-1]["orders"] == 8828


def test_waterfall_keeps_a_lone_small_family_and_skips_an_empty_blend() -> None:
    steps = waterfall(100.0, 0.0, {"Calendar": 20.0, "Horizon": 0.1}, 0.0, 120.1, "")
    assert [s["step"] for s in steps] == [
        "Recent level",
        "Model baseline",
        "Calendar",
        "Horizon",
        "Final forecast",
    ]


def test_reading_names_the_largest_families_and_their_features() -> None:
    steps = waterfall(
        10135.0, 129.0, {"Holidays & closures": -734.0, "Calendar": -489.0}, 413.0, 9454.0, "TFT"
    )
    drivers = pd.DataFrame(
        {
            "feature": ["holiday_group", "shops_closed", "dom"],
            "family": ["Holidays & closures", "Holidays & closures", "Calendar"],
            "value": ["easter", "yes", "1"],
            "orders": [-871.0, 233.0, -141.0],
        }
    )
    text = reading(steps, drivers, "14 days to 2024-03-15", "TFT")
    assert text.startswith("Starts from the recent level of 10,135 (14 days to 2024-03-15).")
    assert (
        "Holidays & closures -734 (including holiday_group=easter -871, shops_closed=yes +233)"
        in text
    )
    assert "Tree models 9,041; TFT blend +413; final forecast 9,454." in text
