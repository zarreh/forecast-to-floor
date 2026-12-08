"""Typed, read-only tools for the AI analyst.

Each tool returns compact JSON. The UI renders the same payload as a chart or table (keyed by
tool name), so numbers shown to the user always come from a tool call, not from the model. Table
results carry a chart spec (see :mod:`forecast_to_floor.agent.charts`).
"""

from __future__ import annotations

import json
import re
from decimal import Decimal
from typing import Any, Literal

import pandas as pd
from langchain_core.tools import BaseTool, tool
from sqlalchemy import Engine, text

from forecast_to_floor import repository as repo
from forecast_to_floor.agent.charts import Chart, Requested, fit
from forecast_to_floor.agent.sql_guard import (
    ALLOWED_SCHEMAS,
    MAX_ROWS,
    SQLRejectedError,
    describe_schema,
    run_query,
)
from forecast_to_floor.forecast.explain import overview_reading

MAX_ROWS_TO_MODEL = 120


def _records(df: pd.DataFrame, limit: int = MAX_ROWS_TO_MODEL) -> list[dict[str, Any]]:
    out = df.head(limit).copy()
    for col in out.columns:
        if pd.api.types.is_datetime64_any_dtype(out[col]):
            out[col] = out[col].dt.strftime("%Y-%m-%d")
        elif pd.api.types.is_float_dtype(out[col]):
            out[col] = out[col].round(4)
        elif out[col].dtype == object and out[col].map(lambda v: isinstance(v, Decimal)).any():
            # Postgres `numeric` (e.g. from round(x::numeric, 1)) arrives as Decimal, which
            # would otherwise serialise as a string.
            out[col] = pd.to_numeric(out[col], errors="coerce").astype(float).round(4)
    records: list[dict[str, Any]] = json.loads(out.to_json(orient="records", date_format="iso"))
    # Plain `date` values (from SQL) serialise as midnight timestamps, with or without a "Z".
    for r in records:
        for k, v in r.items():
            if isinstance(v, str) and v[10:] in ("T00:00:00.000", "T00:00:00.000Z"):
                r[k] = v[:10]
    return records


def _payload(
    kind: str, df: pd.DataFrame | None = None, *, limit: int = MAX_ROWS_TO_MODEL, **extra: Any
) -> str:
    # Summary fields first and rows last, so a truncated context keeps what matters.
    body: dict[str, Any] = {"kind": kind, **extra}
    if df is not None:
        body["n_rows"] = len(df)
        if len(df) > limit:
            body["truncated"] = True
        body["rows"] = _records(df, limit)
    return json.dumps(body, default=str)


DEMAND_SETS = {"oos": "forecast_scenarios", "actual": "actual_demand"}
DAY_NAMES = {
    "mo": "Mon",
    "tu": "Tue",
    "we": "Wed",
    "th": "Thu",
    "fr": "Fri",
    "sa": "Sat",
    "su": "Sun",
}


def days_off(pattern: str) -> str:
    """Spell out a roster pattern: 'off_mosu' -> 'Mon and Sun'."""
    body = pattern.removeprefix("off_")
    days = [
        DAY_NAMES[body[i : i + 2]] for i in range(0, len(body), 2) if body[i : i + 2] in DAY_NAMES
    ]
    return " and ".join(days)


_MISSING_TABLE = re.compile(r'relation "(?:\w+\.)?(\w+)" does not exist')


def table_hint(engine: Engine, message: str) -> str:
    """For a query that named a table in the wrong schema, where that table really is."""
    m = _MISSING_TABLE.search(message)
    if not m:
        return ""
    sql = text(
        "SELECT table_schema || '.' || table_name FROM information_schema.tables "
        "WHERE table_name = :name AND table_schema = ANY(:schemas) ORDER BY 1"
    )
    with engine.connect() as conn:
        found = list(conn.execute(sql, {"name": m.group(1), "schemas": sorted(ALLOWED_SCHEMAS)}))
    if found:
        return f" Did you mean {', '.join(r[0] for r in found)}? Run the query again with it."
    return " Call describe_tables to see the tables."


def as_list(*values: list[str] | str | None) -> list[str]:
    """Warehouse names from whichever spelling a model used: a list, one name, or a comma list."""
    out: list[str] = []
    for v in values:
        items = v.split(",") if isinstance(v, str) else (v or [])
        out += [s.strip() for s in items if s and s.strip() and s.strip() not in out]
    return out


def plan_comparison(evals: pd.DataFrame) -> dict[str, Any]:
    """Stochastic versus deterministic total cost per demand set, precomputed so the model never
    has to compare (or subtract) cost rows itself."""
    out: dict[str, Any] = {}
    for demand_set, g in evals.groupby("demand_set", sort=False):
        cost = g.drop_duplicates("kind").set_index("kind")["total_cost"].astype(float)
        if not {"deterministic", "stochastic"} <= set(cost.index):
            continue
        det, sto = cost["deterministic"], cost["stochastic"]
        pct = round((sto - det) / det * 100, 2) if det else None
        cheaper, dearer = "stochastic", "deterministic"
        if sto >= det:
            cheaper, dearer = dearer, cheaper
        gap = abs(sto - det)
        verdict = f"The {cheaper} plan was cheaper than the {dearer} plan by EUR {gap:,.0f}"
        if pct is not None:
            verdict += f" ({abs(pct):.2f}%)"
        out[DEMAND_SETS.get(str(demand_set), str(demand_set))] = {
            "verdict": verdict,
            "cheaper_plan": cheaper,
            "deterministic_cost": round(det),
            "stochastic_cost": round(sto),
            "stochastic_minus_deterministic": round(sto - det),
            "stochastic_minus_deterministic_pct": pct,
        }
    return out


def build_tools(engine: Engine) -> list[BaseTool]:
    """Bind the tools to a database engine."""

    @tool
    def list_warehouses() -> str:
        """List the 7 warehouses with country, history span and average daily orders (last 90
        days). Use this first when the user names a city or asks 'which warehouses'."""
        chart = Chart(type="bar", x="warehouse", y=["avg_orders_last_90d"])
        return _payload("table", repo.warehouses(engine), chart=chart)

    @tool
    def get_actual_orders(warehouse: str, start: str | None = None, end: str | None = None) -> str:
        """Observed daily orders for one warehouse (training period 2020-12-05..2024-03-15),
        with holiday names. Dates are YYYY-MM-DD. Keep ranges short (≤ 120 days)."""
        df = repo.actuals(engine, warehouse, start, end)
        return _payload("timeseries", df, x="date", y=["orders"], warehouse=warehouse)

    @tool
    def get_forecast(warehouse: str | None = None) -> str:
        """The final forecast for the Kaggle test period (2024-03-16..2024-05-15) with an 80%
        interval (p10..p90). With a warehouse: daily rows plus precomputed period_totals (use
        those; never add up rows yourself). Without (or 'ALL'): per-warehouse totals."""
        if warehouse is not None and warehouse.strip().upper() in {"", "ALL"}:
            warehouse = None
        run = repo.final_run(engine)
        if run is None:
            return _payload("error", message="No final forecast has been produced yet.")
        df = repo.final_forecast(engine, warehouse)
        if df.empty:
            known = sorted(repo.warehouses(engine)["warehouse"])
            return _payload(
                "error",
                message=f"No forecast rows for warehouse '{warehouse}'. Use one of {known}.",
            )
        meta = {
            "model": run["setup"],
            "kaggle_private_mape": run.get("kaggle_private_mape"),
            "kaggle_public_mape": run.get("kaggle_public_mape"),
            "backtest_wmape_confirm": run.get("confirm_wmape"),
        }
        if warehouse is None:
            totals = (
                df.groupby("warehouse")[["yhat", "p10", "p90"]]
                .sum()
                .round(0)
                .reset_index()
                .rename(columns={"yhat": "total_orders", "p10": "p10_total", "p90": "p90_total"})
            )
            chart = Chart(type="bar", x="warehouse", y=["total_orders"])
            note = "Sums of daily values over the period"
            return _payload("table", totals, **meta, note=note, chart=chart)
        period_totals = {
            "total_orders": round(float(df["yhat"].sum())),
            "total_p10": round(float(df["p10"].sum())),
            "total_p90": round(float(df["p90"].sum())),
            "days": len(df),
            "avg_per_day": round(float(df["yhat"].mean())),
        }
        return _payload(
            "forecast",
            df,
            x="date",
            y=["yhat"],
            band=["p10", "p90"],
            warehouse=warehouse,
            period_totals=period_totals,
            **meta,
        )

    @tool
    def get_model_leaderboard(
        split: Literal["tuning", "confirm"] = "tuning",
        best_per_model_type: bool = True,
        model_type: Literal["lightgbm", "xgboost", "arima", "prophet", "tft", "ensemble"]
        | None = None,
        round_name: str | None = None,
        limit: int = 15,
    ) -> str:
        """Backtest leaderboard: mean WMAPE over forecast origins (lower is better), its spread,
        worst origin and bias. best_per_model_type=True (default) shows the best setup of each
        family (LightGBM, XGBoost, ARIMA, Prophet, TFT, ensemble), which is right for 'which
        model won' questions; set it False to list every experiment. 'tuning' origins were used
        for model selection; 'confirm' origins were held back. Setups are named 'round:setup'."""
        df = repo.leaderboard(
            engine, split, round_name, min(limit, 50), model_type, best_per_model_type
        )
        chart = Chart(type="bar", x="setup", y=["wmape_mean"])
        return _payload("table", df, metric="wmape_mean", chart=chart)

    @tool
    def compare_models(
        setups: list[str],
        breakdown: Literal["warehouse", "horizon_week", "dow", "day_type", "origin", "month"],
        split: Literal["tuning", "confirm"] = "tuning",
    ) -> str:
        """Compare WMAPE and bias of 1-6 setups by a breakdown: warehouse, horizon_week (1-9),
        dow, day_type (holiday, pre_holiday, post_holiday, shops_closed, regular), origin or
        month. A setup is a model family ('lightgbm', 'xgboost', 'arima', 'prophet', 'tft',
        'ensemble': its best run) or an exact 'round:setup' label from the leaderboard."""
        try:
            labels = repo.resolve_setups(engine, setups[:6], split)
        except repo.UnknownSetupError as exc:
            return _payload("error", message=str(exc))
        df = repo.model_breakdown(engine, labels, breakdown, split)
        return _payload("grouped_bar", df, x="key", y="wmape", series="setup", breakdown=breakdown)

    @tool
    def get_backtest_series(
        setups: list[str],
        origin: str,
        warehouse: str,
        split: Literal["tuning", "confirm"] = "tuning",
    ) -> str:
        """Forecast vs actual orders for one backtest window and one warehouse, for 1-4 setups
        (model families or 'round:setup' labels). Tuning origins: 2022-03-15, 2022-05-15,
        2022-09-15, 2022-11-15, 2023-05-15, 2023-07-15, 2023-09-15; confirm origins: 2023-03-15,
        2023-11-15, 2024-01-14. Each window covers the 61 days after the origin."""
        try:
            labels = repo.resolve_setups(engine, setups[:4], split)
        except repo.UnknownSetupError as exc:
            return _payload("error", message=str(exc))
        df = repo.backtest_series(engine, labels, origin, warehouse, split)
        return _payload("backtest", df, x="date", y="yhat", actual="y", series="setup")

    @tool
    def get_feature_importance(setup: str, top: int = 15) -> str:
        """Gain-based importance of individual features across a tree model's backtests (one
        list for the whole model, not per warehouse or day): 'lightgbm', 'xgboost' (best run)
        or a 'round:setup' label. For feature families, warehouses, days or why the final
        forecast is high or low, use explain_forecast instead."""
        try:
            (label,) = repo.resolve_setups(engine, [setup])
        except repo.UnknownSetupError as exc:
            return _payload("error", message=str(exc))
        df = repo.feature_importance(engine, label, min(top, 40))
        return _payload("bar", df, x="feature", y="importance")

    @tool
    def explain_forecast(warehouse: str, date: str | None = None) -> str:
        """Why the final forecast is what it is (SHAP on the tree models). Splits a warehouse's
        forecast for one day (date YYYY-MM-DD, 2024-03-16..2024-05-15), or its whole test period
        (no date), into the recent level, the feature families (Recent pattern, Calendar,
        Holidays & closures, Last year, Trend & age, User activity, Warehouse, Horizon) and the
        TFT blend, in orders that add up to the forecast; `drivers` lists the largest single
        features with their values and `reading` summarises it. warehouse='ALL': how much each
        feature family moves each warehouse's daily forecast, as a heatmap. Use for 'why is the
        forecast high/low on …', 'what drives …'s forecast', 'which families matter where'."""
        try:
            if warehouse.strip().upper() == "ALL":
                df = repo.explanation_overview(engine)
                chart = Chart(
                    type="heatmap", x="warehouse", y=["share_of_forecast"], series="family"
                )
                return _payload(
                    "table",
                    df,
                    chart=chart,
                    title="How much each feature family moves the daily forecast",
                    reading=overview_reading(df),
                )
            out = repo.forecast_explanation(engine, warehouse.strip(), date)
        except (repo.NoExplanationError, ValueError) as exc:
            return _payload("error", message=str(exc))
        steps = pd.DataFrame(out["steps"])
        return _payload(
            "table",
            steps,
            chart=Chart(type="waterfall", x="step", y=["orders"]),
            title=out["title"],
            reading=out["reading"],
            holiday=out["holiday"],
            days=out["days"],
            drivers=_records(out["drivers"]),
            blend_note=(
                f"Orders the model attributes to each family; the {out['blend']} blend is what "
                f"the {out['blend']} models add, not explained by SHAP."
            ),
        )

    @tool
    def get_staffing_plan(study: str = "test_period", warehouse: str = "ALL") -> str:
        """Staffing plans built from the forecast: deterministic (point forecast) vs stochastic
        (forecast scenarios). Returns `comparison` (which plan is cheaper, per demand set: use it
        rather than comparing rows), headcount, the cost breakdown (roster, overtime, temps,
        unmet) and service level. warehouse='ALL' for the total. Studies: 'test_period' and the
        backtests 'bt_2023-03-15', 'bt_2023-11-15', 'bt_2024-01-14' (these also have
        actual_demand)."""
        plans = repo.plans(engine, study)
        if plans.empty:
            return _payload("error", message=f"No staffing study '{study}' found.")
        evals = repo.plan_evaluations(engine, study, warehouse)
        return _payload("staffing", evals, comparison=plan_comparison(evals), plans=_records(plans))

    @tool
    def get_roster(plan_id: str, warehouse: str) -> str:
        """Permanent workers per shift and weekly pattern for one plan ('<study>:deterministic'
        or '<study>:stochastic') and warehouse. Each row spells out its days off; use the
        precomputed shift_totals rather than adding rows up."""
        df = repo.plan_roster(engine, plan_id)
        df = df[df["warehouse"] == warehouse].copy()
        df.insert(list(df.columns).index("pattern") + 1, "days_off", df["pattern"].map(days_off))
        totals = {str(k): int(v) for k, v in df.groupby("shift")["workers"].sum().items()}
        chart = Chart(type="heatmap", x="shift", y=["workers"], series="days_off")
        return _payload(
            "table",
            df,
            shift_totals=totals,
            total_workers=int(df["workers"].sum()),
            chart=chart,
        )

    @tool
    def run_staffing_what_if(
        warehouses: list[str] | str | None = None,
        demand_multiplier: float = 1.0,
        minutes_per_order_multiplier: float = 1.0,
        wage_multiplier: float = 1.0,
        overtime_premium: float | None = None,
        temp_premium: float | None = None,
        max_overtime_hours: float | None = None,
        temp_capacity_multiplier: float = 1.0,
        warehouse: list[str] | str | None = None,
    ) -> str:
        """Re-plan staffing for the test period under changed assumptions and compare with the
        baseline plan, for one or more warehouses (warehouses, or warehouse for one). Bounds:
        demand_multiplier 0.7-1.5, minutes_per_order_multiplier 0.7-1.3, wage_multiplier
        0.8-1.5, overtime_premium 1-2.5 (x wage), temp_premium 1-3 (x wage),
        max_overtime_hours 0-4 per worker per shift, temp_capacity_multiplier 0-3."""
        from forecast_to_floor.optim.store import load_params
        from forecast_to_floor.optim.whatif import WhatIfRequest, run_what_if

        names = as_list(warehouses, warehouse)
        if not names:
            return _payload("error", message="Name at least one warehouse, e.g. Prague_1.")
        forecast = repo.final_forecast(engine)
        if forecast.empty:
            return _payload("error", message="No final forecast to plan from yet.")
        req = WhatIfRequest(
            warehouses=names,
            demand_multiplier=demand_multiplier,
            minutes_per_order_multiplier=minutes_per_order_multiplier,
            wage_multiplier=wage_multiplier,
            overtime_premium=overtime_premium,
            temp_premium=temp_premium,
            max_overtime_hours=max_overtime_hours,
            temp_capacity_multiplier=temp_capacity_multiplier,
        )
        forecast["date"] = pd.to_datetime(forecast["date"])
        result = run_what_if(forecast, load_params(engine), req)
        return json.dumps({"kind": "what_if", **result}, default=str)

    @tool
    def describe_tables() -> str:
        """Tables and columns (with descriptions) available to run_sql. Call before writing SQL."""
        return json.dumps({"kind": "schema", "tables": describe_schema(engine)}, default=str)

    @tool
    def run_sql(
        query: str,
        title: str = "",
        chart: Requested = "auto",
        x: str = "",
        y: list[str] | str | None = None,
        series: str = "",
    ) -> str:
        """Run ONE read-only PostgreSQL SELECT over schema-qualified tables in core, forecast or
        optim (max 200 rows), for questions no other tool answers. The dashboard draws the
        result as a chart under your answer: by default one picked from its shape (a line over
        a date column, bars per label, grouped bars or a heatmap for two labels, small multiples
        for one line per warehouse, a scatter for two numeric columns, tiles for one row).
        Always give a short title. To choose the chart, set chart to line, bar, diverging
        (around 0, for bias), heatmap, multiples, scatter, tiles (or table, only when the user
        asks for no chart), with x,
        y (numeric columns to plot) and series (the column whose values each get their own
        line, bar group or heatmap row). A chart that doesn't fit the rows falls back to the
        automatic one, and chart_note says why."""
        try:
            df = run_query(engine, query)
        except SQLRejectedError as exc:
            return _payload("error", message=f"Query rejected: {exc}")
        except Exception as exc:  # database errors go back to the model to fix its SQL
            message = str(exc).splitlines()[0][:300]
            hint = table_hint(engine, message)
            return _payload("error", message=f"Query failed: {message}{hint}")
        # Small models often send one column as a plain string.
        ys = [c.strip() for c in y.split(",")] if isinstance(y, str) else y
        spec, note = fit(chart, _records(df, MAX_ROWS), x, ys, series)
        extra: dict[str, Any] = {"title": title.strip()[:120]} if title.strip() else {}
        if note:
            extra["chart_note"] = note
        return _payload("table", df, limit=MAX_ROWS, **extra, chart=spec, sql=query)

    return [
        list_warehouses,
        get_actual_orders,
        get_forecast,
        get_model_leaderboard,
        compare_models,
        get_backtest_series,
        get_feature_importance,
        explain_forecast,
        get_staffing_plan,
        get_roster,
        run_staffing_what_if,
        describe_tables,
        run_sql,
    ]
