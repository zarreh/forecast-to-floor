"""Read-side queries shared by the AI agent and the dashboard API.

Every function returns a DataFrame (or dict) and never writes. Setups are identified as
``round:setup`` so names are unique across experiment rounds.
"""

from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy import Engine, bindparam, text

BREAKDOWNS = ("warehouse", "horizon_week", "dow", "day_type", "origin", "month", "next_off")


def _read(engine: Engine, sql: str, **params: Any) -> pd.DataFrame:
    stmt = text(sql)
    for k, v in params.items():
        if isinstance(v, list | tuple):
            stmt = stmt.bindparams(bindparam(k, expanding=True))
    return pd.read_sql(stmt, engine, params=params)


def split_label(label: str) -> tuple[str, str]:
    """Split ``round:setup`` into its two parts."""
    if ":" not in label:
        raise ValueError(f"Setup must be given as 'round:setup', got '{label}'")
    round_name, setup = label.split(":", 1)
    return round_name, setup


class UnknownSetupError(ValueError):
    """A setup name that matches no stored backtest."""


def resolve_setups(engine: Engine, names: list[str], split: str = "tuning") -> list[str]:
    """Map loose names to ``round:setup`` labels.

    Accepts an exact ``round:setup``, a model family (``lightgbm``, ``xgboost``, ``arima``,
    ``prophet``, ``tft``, ``ensemble``: its best run) or a bare setup name (latest round wins).
    """
    runs = _read(
        engine,
        """
        SELECT round, setup, model_type, wmape_mean, created_at FROM forecast.backtest_run
        WHERE split = :split ORDER BY wmape_mean
        """,
        split=split,
    )
    runs["label"] = runs["round"] + ":" + runs["setup"]
    out = []
    for raw in names:
        name = raw.strip()
        if name in set(runs["label"]):
            out.append(name)
            continue
        by_type = runs[runs["model_type"] == name.lower()]
        if not by_type.empty:
            out.append(str(by_type["label"].iloc[0]))
            continue
        by_setup = runs[runs["setup"] == name].sort_values("created_at")
        if not by_setup.empty:
            out.append(str(by_setup["label"].iloc[-1]))
            continue
        families = sorted(runs["model_type"].unique())
        raise UnknownSetupError(
            f"Unknown setup '{name}' on {split} origins. Use a model family {families} or a "
            f"'round:setup' label, e.g. {runs['label'].head(3).tolist()}"
        )
    return list(dict.fromkeys(out))


def warehouses(engine: Engine) -> pd.DataFrame:
    """The warehouses with country, history span and mean orders of the last 90 days."""
    return _read(
        engine,
        """
        SELECT w.warehouse, w.city, w.country, w.first_date, w.last_date, w.n_days,
               round(avg(o.orders)::numeric, 0) AS avg_orders_last_90d
        FROM core.warehouse w
        JOIN core.daily_orders o ON o.warehouse = w.warehouse
         AND o.date > w.last_date - 90
        GROUP BY 1, 2, 3, 4, 5, 6 ORDER BY avg_orders_last_90d DESC
        """,
    )


def actuals(
    engine: Engine, warehouse: str | None = None, start: str | None = None, end: str | None = None
) -> pd.DataFrame:
    """Observed daily orders with holiday names, for one warehouse or all, in a range."""
    return _read(
        engine,
        """
        SELECT o.warehouse, o.date, o.orders, c.holiday_name, c.holiday, c.shops_closed
        FROM core.daily_orders o
        JOIN core.calendar c USING (warehouse, date)
        WHERE (CAST(:wh AS text) IS NULL OR o.warehouse = :wh)
          AND (CAST(:start AS date) IS NULL OR o.date >= CAST(:start AS date))
          AND (CAST(:end AS date) IS NULL OR o.date <= CAST(:end AS date))
        ORDER BY o.warehouse, o.date
        """,
        wh=warehouse,
        start=start,
        end=end,
    )


def holidays(
    engine: Engine, warehouse: str | None = None, start: str | None = None, end: str | None = None
) -> pd.DataFrame:
    """Distinct named holiday dates, optionally for one warehouse and a date range."""
    return _read(
        engine,
        """
        SELECT DISTINCT date, holiday_name AS name
        FROM core.calendar
        WHERE holiday_name IS NOT NULL
          AND (CAST(:wh AS text) IS NULL OR warehouse = :wh)
          AND (CAST(:start AS date) IS NULL OR date >= CAST(:start AS date))
          AND (CAST(:end AS date) IS NULL OR date <= CAST(:end AS date))
        ORDER BY date, name
        """,
        wh=warehouse,
        start=start,
        end=end,
    )


def final_run(engine: Engine) -> dict[str, Any] | None:
    """The latest final-forecast run (setup, cutoff, scores) or ``None``."""
    df = _read(engine, "SELECT * FROM forecast.final_run ORDER BY created_at DESC LIMIT 1")
    return None if df.empty else {str(k): v for k, v in df.iloc[0].to_dict().items()}


def final_forecast(engine: Engine, warehouse: str | None = None) -> pd.DataFrame:
    """Daily test-period forecast with P10/P50/P90 and holiday names."""
    return _read(
        engine,
        """
        SELECT f.warehouse, f.date, f.horizon, f.yhat, f.p10, f.p50, f.p90, c.holiday_name
        FROM forecast.final_forecast f
        JOIN forecast.final_run r USING (run_name)
        LEFT JOIN core.calendar c USING (warehouse, date)
        WHERE r.created_at = (SELECT max(created_at) FROM forecast.final_run)
          AND (CAST(:wh AS text) IS NULL OR f.warehouse = :wh)
        ORDER BY f.warehouse, f.date
        """,
        wh=warehouse,
    )


class NoExplanationError(LookupError):
    """The latest final forecast has no stored explanation (run ``f2f forecast explain``)."""


def explained_run(engine: Engine) -> dict[str, Any]:
    """The latest final run with its explanation's blend label, tree share and cutoff.

    Raises:
        NoExplanationError: If there's no final run or it hasn't been explained.
    """
    df = _read(
        engine,
        """
        SELECT r.run_name, r.cutoff, e.blend_label, e.tree_share
        FROM forecast.final_run r JOIN forecast.final_explain_run e USING (run_name)
        WHERE r.created_at = (SELECT max(created_at) FROM forecast.final_run)
        """,
    )
    if df.empty:
        raise NoExplanationError(
            "The latest final forecast has no explanation yet; run `f2f forecast explain`."
        )
    return {str(k): v for k, v in df.iloc[0].to_dict().items()}


def forecast_explanation(
    engine: Engine, warehouse: str, date: str | None = None, top: int = 6
) -> dict[str, Any]:
    """Why the final forecast is what it is, for one warehouse-day or a warehouse's period.

    Returns:
        ``steps`` (a waterfall from the recent level to the forecast, whole orders that add
        up), ``drivers`` (the largest single features), a quotable ``reading`` and context
        (``title``, ``holiday``, ``days``, ``blend``, ``tree_share``, ``run_name``).

    Raises:
        NoExplanationError: If the latest final run has no explanation.
        ValueError: For an unknown warehouse or a date outside the test period.
    """
    from forecast_to_floor.forecast.explain import reading, waterfall

    if date is not None:
        try:
            date = pd.Timestamp(date).date().isoformat()
        except ValueError as exc:
            raise ValueError(f"Give the date as YYYY-MM-DD, not '{date}'.") from exc
    run = explained_run(engine)
    params: dict[str, Any] = {"r": run["run_name"], "wh": warehouse, "d": date}
    days = _read(
        engine,
        """
        SELECT x.date, x.level, x.baseline, x.blend, x.yhat, c.holiday_name
        FROM forecast.final_explanation x
        LEFT JOIN core.calendar c USING (warehouse, date)
        WHERE x.run_name = :r AND x.warehouse = :wh
          AND (CAST(:d AS date) IS NULL OR x.date = CAST(:d AS date))
        ORDER BY x.date
        """,
        **params,
    )
    if days.empty:
        known = _read(
            engine,
            "SELECT DISTINCT warehouse, min(date) OVER () AS first, max(date) OVER () AS last "
            "FROM forecast.final_explanation WHERE run_name = :r ORDER BY warehouse",
            r=run["run_name"],
        )
        if warehouse not in set(known["warehouse"]):
            raise ValueError(
                f"Unknown warehouse '{warehouse}'. Use one of {list(known['warehouse'])}."
            )
        raise ValueError(
            f"No forecast for {warehouse} on {date}; the test period runs "
            f"{known['first'].iloc[0]} to {known['last'].iloc[0]}."
        )
    families = _read(
        engine,
        """
        SELECT family, sum(contribution) AS orders
        FROM forecast.final_contribution
        WHERE run_name = :r AND warehouse = :wh
          AND (CAST(:d AS date) IS NULL OR date = CAST(:d AS date))
        GROUP BY family
        """,
        **params,
    )
    drivers = _read(
        engine,
        """
        SELECT feature, family,
               CASE WHEN CAST(:d AS date) IS NULL THEN NULL ELSE min(value) END AS value,
               sum(contribution) AS orders
        FROM forecast.final_contribution
        WHERE run_name = :r AND warehouse = :wh
          AND (CAST(:d AS date) IS NULL OR date = CAST(:d AS date))
        GROUP BY feature, family
        ORDER BY abs(sum(contribution)) DESC
        LIMIT :top
        """,
        **params,
        top=top,
    )
    drivers["orders"] = drivers["orders"].round(0)
    blend = str(run["blend_label"])
    n = len(days)
    cutoff = run["cutoff"]
    if date is None:
        level_label, level_note = (
            f"Recent level × {n} days",  # noqa: RUF001
            f"mean daily orders over the 14 days to {cutoff}, times {n} days",
        )
    else:
        level_label, level_note = (
            "Recent level",
            f"mean daily orders over the 14 days to {cutoff}",
        )
    steps = waterfall(
        float(days["level"].sum()),
        float(days["baseline"].sum()),
        dict(zip(families["family"], families["orders"].astype(float), strict=True)),
        float(days["blend"].sum()),
        float(days["yhat"].sum()),
        blend,
        level_label=level_label,
    )
    holiday = None
    if date is None:
        title = f"Why {warehouse}'s test-period forecast is {steps[-1]['orders']:,} orders"
    else:
        day = pd.Timestamp(days["date"].iloc[0])
        holiday = days["holiday_name"].iloc[0] or None
        title = (
            f"Why {warehouse}'s forecast is {steps[-1]['orders']:,} on "
            f"{day:%a} {day.day} {day:%b %Y}" + (f" ({holiday})" if holiday else "")
        )
    return {
        "title": title,
        "warehouse": warehouse,
        "date": date,
        "days": n,
        "holiday": holiday,
        "blend": blend,
        "tree_share": float(run["tree_share"]),
        "run_name": run["run_name"],
        "steps": steps,
        "drivers": drivers,
        "reading": reading(steps, drivers, level_note, blend),
    }


def explanation_overview(engine: Engine) -> pd.DataFrame:
    """How much each feature family moves each warehouse's daily forecast, as a share of it:
    the mean absolute daily effect over the test period divided by the mean daily forecast."""
    run = explained_run(engine)
    return _read(
        engine,
        """
        WITH fam AS (
            SELECT warehouse, date, family, sum(contribution) AS orders
            FROM forecast.final_contribution WHERE run_name = :r
            GROUP BY warehouse, date, family
        )
        SELECT f.warehouse, f.family, avg(abs(f.orders)) / avg(x.yhat) AS share_of_forecast
        FROM fam f JOIN forecast.final_explanation x USING (warehouse, date)
        WHERE x.run_name = :r
        GROUP BY f.warehouse, f.family
        ORDER BY f.family, f.warehouse
        """,
        r=run["run_name"],
    )


def leaderboard(
    engine: Engine,
    split: str = "tuning",
    round_name: str | None = None,
    limit: int = 50,
    model_type: str | None = None,
    best_per_model_type: bool = False,
) -> pd.DataFrame:
    """Backtest runs ranked by mean WMAPE; optionally only the best run of each model family."""
    df = _read(
        engine,
        """
        SELECT round || ':' || setup AS setup, model_type, split, round(wmape_mean::numeric, 4)
               AS wmape_mean, round(wmape_std::numeric, 4) AS wmape_std,
               round(wmape_worst::numeric, 4) AS wmape_worst,
               round(bias_mean::numeric, 4) AS bias_mean, round(mape_mean::numeric, 4) AS mape_mean,
               n_origins, round(duration_s::numeric, 0) AS duration_s
        FROM forecast.backtest_run
        WHERE split = :split AND (CAST(:round AS text) IS NULL OR round = :round)
          AND (CAST(:mt AS text) IS NULL OR model_type = :mt)
        ORDER BY wmape_mean
        """,
        split=split,
        round=round_name,
        mt=model_type,
    )
    if best_per_model_type:
        df = df.drop_duplicates("model_type")
    return df.head(limit).reset_index(drop=True)


def model_breakdown(
    engine: Engine, setups: list[str], breakdown: str, split: str = "tuning"
) -> pd.DataFrame:
    """WMAPE and bias of setups by a breakdown (warehouse, horizon week, weekday, day type,
    origin or month).
    """
    if breakdown not in BREAKDOWNS:
        raise ValueError(f"breakdown must be one of {BREAKDOWNS}")
    labels = [f"{r}:{s}" for r, s in map(split_label, setups)]
    return _read(
        engine,
        """
        SELECT r.round || ':' || r.setup AS setup, m.key, round(m.wmape::numeric, 4) AS wmape,
               round(m.bias::numeric, 4) AS bias, m.n
        FROM forecast.backtest_metric m JOIN forecast.backtest_run r USING (run_id)
        WHERE r.round || ':' || r.setup IN :labels AND r.split = :split AND m.breakdown = :b
        ORDER BY m.key, setup
        """,
        labels=labels,
        split=split,
        b=breakdown,
    )


def backtest_series(
    engine: Engine, setups: list[str], origin: str, warehouse: str, split: str = "tuning"
) -> pd.DataFrame:
    """Forecast against actuals for one backtest window and warehouse."""
    labels = [f"{r}:{s}" for r, s in map(split_label, setups)]
    return _read(
        engine,
        """
        SELECT r.round || ':' || r.setup AS setup, p.date, p.y, p.yhat, p.horizon
        FROM forecast.backtest_prediction p JOIN forecast.backtest_run r USING (run_id)
        WHERE r.round || ':' || r.setup IN :labels AND r.split = :split
          AND p.origin = CAST(:origin AS date) AND p.warehouse = :wh
        ORDER BY p.date, setup
        """,
        labels=labels,
        split=split,
        origin=origin,
        wh=warehouse,
    )


def origins(engine: Engine) -> pd.DataFrame:
    """Distinct backtest origins with their split."""
    return _read(
        engine,
        "SELECT DISTINCT origin, split FROM forecast.backtest_prediction ORDER BY origin",
    )


def feature_importance(engine: Engine, setup: str, top: int = 20) -> pd.DataFrame:
    """Gain importance of a tree setup's tuning run, largest first."""
    round_name, name = split_label(setup)
    return _read(
        engine,
        """
        SELECT f.feature, round(f.importance::numeric, 4) AS importance
        FROM forecast.feature_importance f JOIN forecast.backtest_run r USING (run_id)
        WHERE r.round = :round AND r.setup = :setup AND r.split = 'tuning'
        ORDER BY f.importance DESC LIMIT :top
        """,
        round=round_name,
        setup=name,
        top=top,
    )


def plans(engine: Engine, study: str | None = None) -> pd.DataFrame:
    """Staffing plans (headcount, expected cost, status), optionally for one study."""
    return _read(
        engine,
        """
        SELECT plan_id, study, kind, origin, start_date, end_date, n_scenarios, headcount,
               round(expected_cost::numeric, 0) AS expected_cost, status,
               round(solve_seconds::numeric, 1) AS solve_seconds
        FROM optim.plan WHERE (CAST(:study AS text) IS NULL OR study = :study)
        ORDER BY study, kind
        """,
        study=study,
    )


def plan_evaluations(engine: Engine, study: str, warehouse: str | None = "ALL") -> pd.DataFrame:
    """Cost components and service level per plan and demand set."""
    return _read(
        engine,
        """
        SELECT p.kind, e.demand_set, e.warehouse, e.n_scenarios,
               round(e.roster_cost::numeric, 0) AS roster_cost,
               round(e.overtime_cost::numeric, 0) AS overtime_cost,
               round(e.temp_cost::numeric, 0) AS temp_cost,
               round(e.unmet_cost::numeric, 0) AS unmet_cost,
               round(e.total_cost::numeric, 0) AS total_cost,
               round(e.total_cost_p90::numeric, 0) AS total_cost_p90,
               round(e.unmet_hours::numeric, 1) AS unmet_hours,
               round(e.idle_hours::numeric, 0) AS idle_hours,
               round(e.service_level::numeric, 4) AS service_level
        FROM optim.plan_evaluation e JOIN optim.plan p USING (plan_id)
        WHERE p.study = :study AND (CAST(:wh AS text) IS NULL OR e.warehouse = :wh)
        ORDER BY e.demand_set, p.kind, e.warehouse
        """,
        study=study,
        wh=warehouse,
    )


def plan_roster(engine: Engine, plan_id: str) -> pd.DataFrame:
    """Permanent workers per warehouse, shift and weekly pattern."""
    return _read(
        engine,
        """
        SELECT warehouse, shift, pattern, workers FROM optim.plan_roster
        WHERE plan_id = :p ORDER BY warehouse, shift, workers DESC
        """,
        p=plan_id,
    )


def plan_daily(engine: Engine, plan_id: str, warehouse: str | None = None) -> pd.DataFrame:
    """Daily required, rostered, overtime, temp and unmet hours of a plan."""
    return _read(
        engine,
        """
        SELECT warehouse, date, shift, round(required::numeric, 1) AS required,
               round(rostered::numeric, 1) AS rostered, round(overtime::numeric, 1) AS overtime,
               round(temp::numeric, 1) AS temp, round(unmet::numeric, 1) AS unmet
        FROM optim.plan_daily WHERE plan_id = :p
          AND (CAST(:wh AS text) IS NULL OR warehouse = :wh)
        ORDER BY warehouse, date, shift
        """,
        p=plan_id,
        wh=warehouse,
    )
