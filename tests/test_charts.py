import json

import pandas as pd
import pytest

from forecast_to_floor.agent.charts import fit, pick


def _days(n: int, start: str = "2024-01-01") -> list[str]:
    return [d.strftime("%Y-%m-%d") for d in pd.date_range(start, periods=n)]


WAREHOUSES = ["Prague_1", "Prague_2", "Brno_1", "Budapest_1", "Munich_1", "Frankfurt_1", "Prague_3"]


@pytest.mark.parametrize(
    ("rows", "expected"),
    [
        ([{"hourly_wage": 16.5, "minutes_per_order": 9.0}], {"type": "tiles"}),
        (
            [{"warehouse": w, "orders": i * 10.0} for i, w in enumerate(WAREHOUSES)],
            {"type": "bar", "x": "warehouse", "y": ["orders"]},
        ),
        (
            [{"warehouse": w, "bias_mean": i - 3.0} for i, w in enumerate(WAREHOUSES)],
            {"type": "diverging", "x": "warehouse", "y": ["bias_mean"]},
        ),
        # A numeric calendar column is a label, not a measure.
        (
            [{"dow": d, "avg_orders": 5000.0 + d} for d in range(7)],
            {"type": "bar", "x": "dow", "y": ["avg_orders"]},
        ),
        (
            [{"date": d, "orders": float(i)} for i, d in enumerate(_days(30))],
            {"type": "line", "x": "date", "y": ["orders"]},
        ),
        (
            [{"snow": float(i % 5), "orders": 100.0 + i} for i in range(20)],
            {"type": "scatter", "x": "snow", "y": ["orders"]},
        ),
    ],
)
def test_pick_by_shape(rows: list[dict[str, object]], expected: dict[str, object]) -> None:
    assert pick(rows) == expected


def test_pick_reads_year_months_as_time() -> None:
    rows = [
        {"month": f"2023-{m:02d}", "warehouse": w, "orders": 1.0}
        for m in range(1, 7)
        for w in WAREHOUSES[:3]
    ]
    assert pick(rows) == {"type": "line", "x": "month", "y": ["orders"], "series": "warehouse"}


def test_pick_draws_a_ranking_over_dates_as_bars() -> None:
    days = ["2023-12-23", "2023-12-22", "2022-12-23", "2023-12-21"]
    busiest = [{"date": d, "orders": 18000.0 - i * 1000} for i, d in enumerate(days)]
    assert pick(busiest) == {"type": "bar", "x": "date", "y": ["orders"]}
    # Ordered by date, the same rows are a line.
    assert pick(sorted(busiest, key=lambda r: str(r["date"])))["type"] == "line"


def test_pick_splits_dated_rows_into_lines_multiples_or_heatmap() -> None:
    def rows(n_series: int) -> list[dict[str, object]]:
        names = [f"wh_{i}" for i in range(n_series)]
        return [{"month": d, "warehouse": w, "orders": 1.0} for d in _days(6) for w in names]

    # "month" holds dates here, so it is the time axis, not a numeric label.
    assert pick(rows(3)) == {"type": "line", "x": "month", "y": ["orders"], "series": "warehouse"}
    assert pick(rows(7))["type"] == "multiples"
    assert pick(rows(30))["type"] == "heatmap"


def test_pick_two_labels_grouped_bars_or_heatmap() -> None:
    years = [{"warehouse": w, "year": y, "total": 1.0} for w in WAREHOUSES for y in (2022, 2023)]
    assert pick(years) == {"type": "bar", "x": "warehouse", "y": ["total"], "series": "year"}
    origins = [f"o{i}" for i in range(7)]
    grid = [{"warehouse": w, "origin_name": o, "wmape": 0.05} for w in WAREHOUSES for o in origins]
    assert pick(grid) == {
        "type": "heatmap",
        "x": "origin_name",
        "y": ["wmape"],
        "series": "warehouse",
    }


def test_pick_gives_up_on_shapes_that_would_hide_rows() -> None:
    assert pick([{"warehouse": "Prague_1"}, {"warehouse": "Brno_1"}]) is None
    repeated = [{"warehouse": "Prague_1", "orders": 1.0}, {"warehouse": "Prague_1", "orders": 2.0}]
    assert pick(repeated) is None
    assert pick([]) is None


DOW_ROWS = [{"dow": d, "avg_orders": 5000.0 + d, "n": 100} for d in range(7)]


def test_fit_draws_a_request_that_fits() -> None:
    chart, note = fit("line", DOW_ROWS, x="dow", y=["avg_orders"])
    assert chart == {"type": "line", "x": "dow", "y": ["avg_orders"]} and note is None
    # y defaults to the first measure that isn't x.
    assert fit("bar", DOW_ROWS, x="dow")[0] == {"type": "bar", "x": "dow", "y": ["avg_orders"]}
    assert fit("table", DOW_ROWS) == (None, None)
    assert fit("auto", DOW_ROWS) == (pick(DOW_ROWS), None)


@pytest.mark.parametrize(
    ("kind", "kwargs", "reason"),
    [
        ("bar", {"x": "weekday", "y": ["avg_orders"]}, "x column 'weekday' is not in the result"),
        ("line", {"x": "dow", "y": ["orders"]}, "column 'orders' is not in the result"),
        ("multiples", {"x": "dow", "y": ["avg_orders"]}, "needs a series column"),
        ("tiles", {}, "tiles show a single row"),
        ("scatter", {"x": "dow", "y": ["avg_orders"]}, "needs a numeric x"),
    ],
)
def test_fit_falls_back_with_a_note(kind: str, kwargs: dict[str, object], reason: str) -> None:
    chart, note = fit(kind, DOW_ROWS, **kwargs)  # type: ignore[arg-type]
    assert chart == pick(DOW_ROWS)
    assert note is not None and reason in note and "Columns: dow, avg_orders, n" in note


def test_fit_refuses_charts_that_hide_rows_or_overflow() -> None:
    repeated = [{"warehouse": "Prague_1", "orders": float(i)} for i in range(3)]
    _, note = fit("bar", repeated, x="warehouse", y=["orders"])
    assert note is not None and "aggregate with GROUP BY" in note
    text = [{"day": d, "label": "x", "orders": 1.0} for d in range(3)]
    _, note = fit("line", text, x="day", y=["label"])
    assert note is not None and "'label' is not numeric" in note
    many = [{"d": d, "warehouse": f"w{i}", "orders": 1.0} for d in _days(2) for i in range(9)]
    _, note = fit("line", many, x="d", y=["orders"], series="warehouse")
    assert note is not None and "has 9 values" in note


def test_fit_takes_missing_axes_from_the_picked_chart() -> None:
    rows = [{"month": m, "warehouse": w, "orders": 1.0} for m in _days(4) for w in ("a", "b")]
    chart, note = fit("multiples", rows)
    assert chart == {"type": "multiples", "x": "month", "y": ["orders"], "series": "warehouse"}
    assert note is None


def test_fit_drops_a_series_that_adds_nothing() -> None:
    wide = [{"warehouse": w, "total_2022": 1.0, "total_2023": 2.0} for w in WAREHOUSES]
    ys = ["total_2022", "total_2023"]
    chart, note = fit("bar", wide, x="warehouse", y=ys, series="warehouse")
    assert chart == {"type": "bar", "x": "warehouse", "y": ["total_2022", "total_2023"]}
    assert note is None


def test_fit_keeps_one_measure_per_series_and_scatter_allows_shared_x() -> None:
    rows = [{"d": d, "warehouse": w, "orders": 1.0, "n": 2} for d in _days(3) for w in ("a", "b")]
    chart, _ = fit("line", rows, x="d", y=["orders", "n"], series="warehouse")
    assert chart == {"type": "line", "x": "d", "y": ["orders"], "series": "warehouse"}
    points = [{"snow": s, "orders": o} for s, o in [(0.0, 1.0), (0.0, 2.0), (3.0, 1.5)]]
    assert fit("scatter", points, x="snow", y=["orders"]) == (
        {"type": "scatter", "x": "snow", "y": ["orders"]},
        None,
    )


@pytest.mark.db
def test_run_sql_returns_a_chart_spec() -> None:
    from forecast_to_floor.agent.tools import build_tools
    from forecast_to_floor.db.engine import get_engine

    tools = {t.name: t for t in build_tools(get_engine())}
    query = (
        "SELECT warehouse, round(avg(orders)::numeric) AS avg_orders FROM core.daily_orders "
        "GROUP BY warehouse ORDER BY 2 DESC"
    )
    auto = json.loads(tools["run_sql"].invoke({"query": query, "title": "Average orders"}))
    assert auto["chart"] == {"type": "bar", "x": "warehouse", "y": ["avg_orders"]}
    assert auto["title"] == "Average orders" and "chart_note" not in auto
    wrong = json.loads(tools["run_sql"].invoke({"query": query, "chart": "line", "x": "wh"}))
    assert wrong["chart"]["type"] == "bar" and "x column 'wh'" in wrong["chart_note"]
    one_y = {"query": query, "chart": "bar", "x": "warehouse", "y": "avg_orders"}
    assert json.loads(tools["run_sql"].invoke(one_y))["chart"]["y"] == ["avg_orders"]
    wrong_schema = json.loads(
        tools["run_sql"].invoke({"query": "SELECT * FROM core.warehouse_params"})
    )
    assert "Did you mean optim.warehouse_params?" in wrong_schema["message"]
    roster = json.loads(
        tools["get_roster"].invoke({"plan_id": "test_period:stochastic", "warehouse": "Prague_1"})
    )
    assert roster["chart"]["type"] == "heatmap"
