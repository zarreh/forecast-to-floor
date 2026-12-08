"""How the dashboard draws a table result.

Every table a tool returns carries a chart spec: the one the model asks for when it fits the rows,
otherwise one picked from the rows' shape. A request that doesn't fit falls back to the picked
chart with a note naming the real columns, so a wrong column name never fails the call. Pure, so
tested.
"""

from __future__ import annotations

import re
from itertools import pairwise
from typing import Any, Literal, Required, TypedDict

ChartType = Literal[
    "line", "bar", "diverging", "heatmap", "multiples", "scatter", "tiles", "waterfall"
]
Requested = Literal[
    "auto", "table", "line", "bar", "diverging", "heatmap", "multiples", "scatter", "tiles"
]
Row = dict[str, Any]


class Chart(TypedDict, total=False):
    """How the app draws rows; the rows are always available as a table too.

    - ``line``: the ``y`` columns over ``x`` (dates or categories), one line per ``series`` value.
    - ``bar``: the ``y`` columns per ``x``, in the rows' order; grouped by ``series`` if given.
    - ``diverging``: bars of ``y`` around 0, over and under in different colours (bias).
    - ``heatmap``: a grid of ``x`` by ``series``, coloured by the first ``y``.
    - ``multiples``: a small line of the first ``y`` over ``x`` for each ``series`` value.
    - ``scatter``: the first ``y`` against a numeric ``x``, coloured by ``series``.
    - ``tiles``: a single row's values.
    - ``waterfall``: a running total of ``y`` over ``x``; the first and last rows are totals
      drawn from zero, the rows between are steps up or down. Set by tools whose rows add up
      (``explain_forecast``); never picked, and ``run_sql`` can't request it.
    """

    type: Required[ChartType]
    x: str
    y: list[str]
    series: str


#: Lines per chart before small multiples take over; multiples before a heatmap does.
LINE_SERIES = 4
MAX_SERIES = 8
MAX_MULTIPLES = 12
HEATMAP_ROWS = 40
HEATMAP_COLUMNS = 60
#: Numeric columns that name or order things rather than measure them.
LABEL_COLUMNS = frozenset(
    {
        "id",
        "year",
        "quarter",
        "month",
        "week",
        "week_of_year",
        "dow",
        "isodow",
        "day_of_week",
        "weekday",
        "day",
        "horizon",
        "horizon_week",
    }
)
# Days ("2024-03-15", timestamps too) and months ("2024-03", as from to_char(date, 'YYYY-MM')).
_DATE = re.compile(r"\d{4}-\d{2}(-\d{2}|$)")
_SPLIT = {"line", "bar", "heatmap", "multiples", "scatter"}
_NEEDS_SERIES = {"heatmap", "multiples"}


def is_label(column: str) -> bool:
    """IDs and calendar parts name things rather than measure them, even when they're numbers."""
    return column in LABEL_COLUMNS or column.endswith("_id")


def _values(rows: list[Row], column: str) -> list[Any]:
    return [r[column] for r in rows if r.get(column) is not None]


def is_measure(rows: list[Row], column: str) -> bool:
    values = _values(rows, column)
    return bool(values) and not is_label(column) and all(type(v) in (int, float) for v in values)


def is_dated(rows: list[Row], column: str) -> bool:
    values = _values(rows, column)
    return bool(values) and all(isinstance(v, str) and _DATE.match(v) for v in values)


def one_row_each(rows: list[Row], *columns: str) -> bool:
    """Whether each value of the columns is one row, so a chart over them hides no row."""
    return len({tuple(str(r.get(c)) for c in columns) for r in rows}) == len(rows)


def _count(rows: list[Row], column: str) -> int:
    return len({str(r.get(column)) for r in rows})


def _monotone(values: list[Any]) -> bool:
    pairs = list(pairwise(values))
    return all(a <= b for a, b in pairs) or all(a >= b for a, b in pairs)


def ranked(rows: list[Row], measure: str, by: str) -> bool:
    """Whether the rows are a ranking: ordered by the measure (as ``ORDER BY orders DESC``) but not
    by ``by``, such as the busiest days. A line through them would join unrelated points."""
    values = [r.get(measure) for r in rows]
    if len(rows) < 3 or any(type(v) not in (int, float) for v in values) or len(set(values)) < 2:
        return False
    return _monotone(values) and not _monotone([str(r.get(by)) for r in rows])


def _heatmap(rows: list[Row], x: str, series: str, measure: str) -> Chart | None:
    """A grid of ``x`` by ``series``, when each cell is one row and it fits on a screen."""
    fits = _count(rows, x) <= HEATMAP_COLUMNS and _count(rows, series) <= HEATMAP_ROWS
    if fits and one_row_each(rows, x, series):
        return Chart(type="heatmap", x=x, y=[measure], series=series)
    return None


def pick(rows: list[Row]) -> Chart | None:
    """A chart for rows by their shape, against the first measure:

    - one row: tiles;
    - only measures: a scatter of the second against the first;
    - a label column, one row each: bars, or diverging bars for a bias;
    - two labels, one row each pair: grouped bars when one has at most ``LINE_SERIES`` values,
      else a heatmap;
    - a date column: a line, or bars when the rows are ranked by the measure rather than by date;
      repeated dates split it by a label, one row each, into a few lines, small multiples or,
      past those, a heatmap.

    A shape no chart shows without hiding rows gets none: a table.
    """
    if len(rows) == 1:
        return Chart(type="tiles")
    columns = list(rows[0]) if rows else []
    measures = [c for c in columns if is_measure(rows, c)]
    if not measures:
        return None
    measure = measures[0]
    time = next((c for c in columns if is_dated(rows, c)), None)
    labels = [c for c in columns if c not in measures and c != time]
    if time is None:
        if not labels:
            if len(measures) >= 2:
                return Chart(type="scatter", x=measures[0], y=[measures[1]])
            return None
        x = next((c for c in labels if one_row_each(rows, c)), None)
        if x:
            return Chart(type="diverging" if "bias" in measure else "bar", x=x, y=[measure])
        pair = next(
            ((a, b) for a in labels for b in labels if a != b and one_row_each(rows, a, b)), None
        )
        if pair is None:
            return None
        few, many = sorted(pair, key=lambda c: _count(rows, c))
        if _count(rows, few) <= LINE_SERIES:
            return Chart(type="bar", x=many, y=[measure], series=few)
        return _heatmap(rows, pair[1], pair[0], measure)
    if one_row_each(rows, time):
        kind: ChartType = "bar" if ranked(rows, measure, time) else "line"
        return Chart(type=kind, x=time, y=[measure])
    series = next((c for c in labels if one_row_each(rows, time, c)), None)
    if series is None:
        return None
    count = _count(rows, series)
    if count <= LINE_SERIES:
        return Chart(type="line", x=time, y=[measure], series=series)
    if count <= MAX_MULTIPLES:
        return Chart(type="multiples", x=time, y=[measure], series=series)
    return _heatmap(rows, time, series, measure)


def _problem(kind: str, x: str, y: list[str], series: str | None, rows: list[Row]) -> str | None:
    """Why the requested chart can't draw the rows, or None if it can."""
    columns = list(rows[0]) if rows else []
    if not rows:
        return "the query returned no rows"
    if kind == "tiles":
        return None if len(rows) == 1 else "tiles show a single row"
    if x not in columns:
        return f"x column '{x}' is not in the result"
    missing = [c for c in [*y, *([series] if series else [])] if c not in columns]
    if missing:
        return f"column '{missing[0]}' is not in the result"
    if not y:
        return "no numeric column to plot"
    not_numeric = [c for c in y if not is_measure(rows, c)]
    if not_numeric:
        return f"y column '{not_numeric[0]}' is not numeric"
    if kind in _NEEDS_SERIES and not series:
        return f"a {kind} chart needs a series column"
    if kind == "scatter":
        return None if is_measure(rows, x) else f"a scatter needs a numeric x, and '{x}' isn't"
    if not one_row_each(rows, x, *([series] if series else [])):
        keys = f"{x}, {series}" if series else x
        return f"several rows share an x value ({keys}); aggregate with GROUP BY"
    limit = {"multiples": MAX_MULTIPLES, "heatmap": HEATMAP_ROWS}.get(kind, MAX_SERIES)
    if series and _count(rows, series) > limit:
        return f"'{series}' has {_count(rows, series)} values; a {kind} chart takes {limit}"
    if kind == "heatmap" and _count(rows, x) > HEATMAP_COLUMNS:
        return f"'{x}' has more than {HEATMAP_COLUMNS} values"
    return None


def fit(
    kind: Requested,
    rows: list[Row],
    x: str = "",
    y: list[str] | None = None,
    series: str = "",
) -> tuple[Chart | None, str | None]:
    """The chart asked for when it fits the rows, else the picked one, plus a note saying why the
    request was not drawn. ``auto`` picks; ``table`` draws no chart."""
    if kind == "table":
        return None, None
    picked = pick(rows)
    if kind == "auto":
        return picked, None
    # A request that names only the chart type takes its axes from the picked chart.
    if not x and picked and picked.get("x"):
        x = picked["x"]
        series = series or picked.get("series", "")
    columns = list(rows[0]) if rows else []
    # A series that adds nothing (x already has one row each, or it is x itself) is dropped, so
    # several y columns become grouped bars or lines instead.
    useless = series == x or (x in columns and one_row_each(rows, x))
    split = series if series and kind in _SPLIT and not useless else None
    wanted = [c for c in y or [] if c] or [
        c for c in columns if c not in (x, split) and is_measure(rows, c)
    ][:1]
    if split:
        wanted = wanted[:1]
    problem = _problem(kind, x, wanted, split, rows)
    if problem:
        note = f"Requested {kind} chart not drawn: {problem}. Columns: {', '.join(columns)}."
        return picked, note
    if kind == "tiles":
        return Chart(type="tiles"), None
    chart = Chart(type=kind, x=x, y=wanted[:4])
    if split:
        chart["series"] = split
    return chart, None
