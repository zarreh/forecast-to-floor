"""SQLAlchemy table definitions for the curated ``core`` schema.

``raw`` holds the competition CSVs as landed (written by the loader). ``core`` is the typed,
cleaned layer everything downstream reads. Later phases add tables to ``forecast``, ``optim``
and ``app`` through new Alembic migrations.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, MetaData, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "pk": "pk_%(table_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
        }
    )


class Warehouse(Base):
    __tablename__ = "warehouse"
    __table_args__ = {"schema": "core", "comment": "One row per fulfilment warehouse."}

    warehouse: Mapped[str] = mapped_column(String(32), primary_key=True)
    city: Mapped[str] = mapped_column(String(32))
    country: Mapped[str] = mapped_column(String(2), comment="ISO 3166-1 alpha-2")
    first_date: Mapped[dt.date] = mapped_column(Date, comment="First day with orders")
    last_date: Mapped[dt.date] = mapped_column(Date, comment="Last day with orders in train")
    n_days: Mapped[int] = mapped_column(Integer, comment="Days with orders in train")


class Calendar(Base):
    __tablename__ = "calendar"
    __table_args__ = {
        "schema": "core",
        "comment": "Daily calendar per warehouse, train and future. Flags that exist only in "
        "train are NULL for future dates and must never be used as future covariates.",
    }

    warehouse: Mapped[str] = mapped_column(ForeignKey("core.warehouse.warehouse"), primary_key=True)
    date: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    period: Mapped[str] = mapped_column(String(8), comment="'train' or 'future'")
    # Known in advance (present in both train and test calendars)
    holiday_name: Mapped[str | None] = mapped_column(String(128))
    holiday: Mapped[bool] = mapped_column(Boolean)
    shops_closed: Mapped[bool] = mapped_column(Boolean)
    winter_school_holidays: Mapped[bool] = mapped_column(Boolean)
    school_holidays: Mapped[bool] = mapped_column(Boolean)
    # Train-only (observed after the fact)
    shutdown: Mapped[bool | None] = mapped_column(Boolean)
    mini_shutdown: Mapped[bool | None] = mapped_column(Boolean)
    warehouse_limited: Mapped[bool | None] = mapped_column(Boolean)
    blackout: Mapped[bool | None] = mapped_column(Boolean)
    mov_change: Mapped[float | None] = mapped_column(Float, comment="Minimum order value change")
    frankfurt_shutdown: Mapped[bool | None] = mapped_column(Boolean)
    precipitation: Mapped[float | None] = mapped_column(Float)
    snow: Mapped[float | None] = mapped_column(Float)


class DailyOrders(Base):
    __tablename__ = "daily_orders"
    __table_args__ = {"schema": "core", "comment": "Observed daily orders (training period)."}

    warehouse: Mapped[str] = mapped_column(ForeignKey("core.warehouse.warehouse"), primary_key=True)
    date: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    orders: Mapped[float] = mapped_column(Float)
    user_activity_1: Mapped[float | None] = mapped_column(Float)
    user_activity_2: Mapped[float | None] = mapped_column(Float)


class ForecastTarget(Base):
    __tablename__ = "forecast_target"
    __table_args__ = {
        "schema": "core",
        "comment": "Rows to forecast for the Kaggle test period (actuals are hidden).",
    }

    id: Mapped[str] = mapped_column(String(48), primary_key=True, comment="Kaggle row id")
    warehouse: Mapped[str] = mapped_column(ForeignKey("core.warehouse.warehouse"))
    date: Mapped[dt.date] = mapped_column(Date)


# --------------------------------------------------------------------------- forecast schema


class BacktestRun(Base):
    __tablename__ = "backtest_run"
    __table_args__ = {
        "schema": "forecast",
        "comment": "One row per (experiment round, setup, split) backtest.",
    }

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True, comment="MLflow run id")
    round: Mapped[str] = mapped_column(String(64), index=True)
    setup: Mapped[str] = mapped_column(String(128))
    model_type: Mapped[str] = mapped_column(String(32))
    split: Mapped[str] = mapped_column(String(16), comment="tuning, confirm or all")
    spec: Mapped[dict[str, Any]] = mapped_column(JSONB, comment="Full model + feature config")
    wmape_mean: Mapped[float] = mapped_column(Float)
    wmape_std: Mapped[float] = mapped_column(Float)
    wmape_worst: Mapped[float] = mapped_column(Float)
    wmape_pooled: Mapped[float] = mapped_column(Float)
    bias_mean: Mapped[float] = mapped_column(Float)
    mape_mean: Mapped[float] = mapped_column(Float)
    n_origins: Mapped[int] = mapped_column(Integer)
    duration_s: Mapped[float] = mapped_column(Float)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))


class BacktestPrediction(Base):
    __tablename__ = "backtest_prediction"
    __table_args__ = {"schema": "forecast", "comment": "Row-level backtest forecasts and actuals."}

    run_id: Mapped[str] = mapped_column(
        ForeignKey("forecast.backtest_run.run_id", ondelete="CASCADE"), primary_key=True
    )
    origin: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    warehouse: Mapped[str] = mapped_column(String(32), primary_key=True)
    date: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    split: Mapped[str] = mapped_column(String(16))
    horizon: Mapped[int] = mapped_column(Integer)
    y: Mapped[float] = mapped_column(Float)
    yhat: Mapped[float] = mapped_column(Float)


class BacktestMetric(Base):
    __tablename__ = "backtest_metric"
    __table_args__ = {
        "schema": "forecast",
        "comment": "Pooled metrics per breakdown value (e.g. breakdown=warehouse, key=Brno_1).",
    }

    run_id: Mapped[str] = mapped_column(
        ForeignKey("forecast.backtest_run.run_id", ondelete="CASCADE"), primary_key=True
    )
    breakdown: Mapped[str] = mapped_column(String(32), primary_key=True)
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    wmape: Mapped[float] = mapped_column(Float)
    bias: Mapped[float] = mapped_column(Float)
    mape: Mapped[float] = mapped_column(Float)
    n: Mapped[int] = mapped_column(Integer)


class FeatureImportance(Base):
    __tablename__ = "feature_importance"
    __table_args__ = {
        "schema": "forecast",
        "comment": "Gain importance per feature, averaged over origins (tree models only).",
    }

    run_id: Mapped[str] = mapped_column(
        ForeignKey("forecast.backtest_run.run_id", ondelete="CASCADE"), primary_key=True
    )
    feature: Mapped[str] = mapped_column(String(64), primary_key=True)
    importance: Mapped[float] = mapped_column(Float)


class FinalRun(Base):
    __tablename__ = "final_run"
    __table_args__ = {
        "schema": "forecast",
        "comment": "The selected setup used for the test-period forecast, and its Kaggle score.",
    }

    run_name: Mapped[str] = mapped_column(String(64), primary_key=True)
    setup: Mapped[str] = mapped_column(String(128), comment="round:setup or ensemble name")
    spec: Mapped[dict[str, Any]] = mapped_column(JSONB)
    cutoff: Mapped[dt.date] = mapped_column(Date, comment="Last observed day (forecast origin)")
    tuning_wmape: Mapped[float | None] = mapped_column(Float)
    confirm_wmape: Mapped[float | None] = mapped_column(Float)
    kaggle_public_mape: Mapped[float | None] = mapped_column(Float)
    kaggle_private_mape: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))


class FinalForecast(Base):
    __tablename__ = "final_forecast"
    __table_args__ = {
        "schema": "forecast",
        "comment": "Test-period forecast (2024-03-16 to 2024-05-15) with 80% interval.",
    }

    run_name: Mapped[str] = mapped_column(
        ForeignKey("forecast.final_run.run_name", ondelete="CASCADE"), primary_key=True
    )
    warehouse: Mapped[str] = mapped_column(String(32), primary_key=True)
    date: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    id: Mapped[str] = mapped_column(String(48), comment="Kaggle row id")
    horizon: Mapped[int] = mapped_column(Integer)
    yhat: Mapped[float] = mapped_column(Float, comment="Point forecast (orders)")
    p10: Mapped[float] = mapped_column(Float)
    p50: Mapped[float] = mapped_column(Float)
    p90: Mapped[float] = mapped_column(Float)


class FinalExplainRun(Base):
    __tablename__ = "final_explain_run"
    __table_args__ = {
        "schema": "forecast",
        "comment": "How a final forecast was explained: method, tree members and checks.",
    }

    run_name: Mapped[str] = mapped_column(
        ForeignKey("forecast.final_run.run_name", ondelete="CASCADE"), primary_key=True
    )
    method: Mapped[str] = mapped_column(String(128))
    tree_members: Mapped[dict[str, Any]] = mapped_column(
        JSONB, comment="Explained tree members and their ensemble weights"
    )
    tree_share: Mapped[float] = mapped_column(
        Float, comment="Weight of the tree members in the ensemble (0 to 1)"
    )
    blend_label: Mapped[str] = mapped_column(
        String(64), comment="Non-tree members whose share is the blend term, e.g. TFT"
    )
    refit: Mapped[bool] = mapped_column(
        Boolean, comment="Tree members were refitted (same data and seeds) to explain them"
    )
    max_shap_error: Mapped[float] = mapped_column(
        Float, comment="Largest gap between summed TreeSHAP values and a prediction"
    )
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))


class FinalExplanation(Base):
    __tablename__ = "final_explanation"
    __table_args__ = {
        "schema": "forecast",
        "comment": "Final forecast per day: level + baseline + features + blend = yhat (orders).",
    }

    run_name: Mapped[str] = mapped_column(
        ForeignKey("forecast.final_explain_run.run_name", ondelete="CASCADE"), primary_key=True
    )
    warehouse: Mapped[str] = mapped_column(String(32), primary_key=True)
    date: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    level: Mapped[float] = mapped_column(
        Float, comment="Recent level: mean daily orders over the 14 days to the cutoff"
    )
    baseline: Mapped[float] = mapped_column(
        Float, comment="Tree models' expected value relative to the level, in orders"
    )
    trees_yhat: Mapped[float] = mapped_column(Float, comment="Weighted tree-model forecast")
    blend: Mapped[float] = mapped_column(
        Float, comment="Final minus tree forecast: what the non-tree members (TFT) add"
    )
    yhat: Mapped[float] = mapped_column(Float, comment="Final forecast (orders)")


class FinalContribution(Base):
    __tablename__ = "final_contribution"
    __table_args__ = {
        "schema": "forecast",
        "comment": "TreeSHAP contribution of each feature to a final forecast day, in orders.",
    }

    run_name: Mapped[str] = mapped_column(
        ForeignKey("forecast.final_explain_run.run_name", ondelete="CASCADE"), primary_key=True
    )
    warehouse: Mapped[str] = mapped_column(String(32), primary_key=True)
    date: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    feature: Mapped[str] = mapped_column(String(64), primary_key=True)
    family: Mapped[str] = mapped_column(String(32), comment="Display family, e.g. Calendar")
    value: Mapped[str | None] = mapped_column(String(64), comment="Feature value, readable")
    contribution: Mapped[float] = mapped_column(
        Float, comment="Orders this feature adds (+) or removes (-), weighted over tree members"
    )


# --------------------------------------------------------------------------- optim schema


class WarehouseParams(Base):
    __tablename__ = "warehouse_params"
    __table_args__ = {"schema": "optim", "comment": "Synthetic labour parameters per warehouse."}

    warehouse: Mapped[str] = mapped_column(String(32), primary_key=True)
    country: Mapped[str] = mapped_column(String(2))
    minutes_per_order: Mapped[float] = mapped_column(Float)
    hourly_wage: Mapped[float] = mapped_column(Float, comment="EUR per hour")
    avg_daily_orders: Mapped[float] = mapped_column(Float)
    max_headcount: Mapped[int] = mapped_column(Integer)
    min_staff_per_shift: Mapped[int] = mapped_column(Integer)
    temp_cap_early: Mapped[float] = mapped_column(Float, comment="Temp hours per day")
    temp_cap_late: Mapped[float] = mapped_column(Float)
    temp_cap_night: Mapped[float] = mapped_column(Float)


class ParamSet(Base):
    __tablename__ = "param_set"
    __table_args__ = {
        "schema": "optim",
        "comment": "Shifts, patterns, pools and cost multipliers as JSON (one row).",
    }

    name: Mapped[str] = mapped_column(String(32), primary_key=True)
    content: Mapped[dict[str, Any]] = mapped_column(JSONB)


class Plan(Base):
    __tablename__ = "plan"
    __table_args__ = {"schema": "optim", "comment": "One staffing plan (roster + recourse)."}

    plan_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    study: Mapped[str] = mapped_column(String(64), index=True, comment="e.g. test_period")
    kind: Mapped[str] = mapped_column(String(16), comment="deterministic or stochastic")
    origin: Mapped[dt.date] = mapped_column(Date, comment="Forecast origin")
    start_date: Mapped[dt.date] = mapped_column(Date)
    end_date: Mapped[dt.date] = mapped_column(Date)
    n_scenarios: Mapped[int] = mapped_column(Integer)
    headcount: Mapped[int] = mapped_column(Integer)
    expected_cost: Mapped[float] = mapped_column(Float, comment="Objective (EUR)")
    costs: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(32))
    solve_seconds: Mapped[float] = mapped_column(Float)
    settings: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))


class PlanRoster(Base):
    __tablename__ = "plan_roster"
    __table_args__ = {"schema": "optim", "comment": "Permanent workers per pattern and shift."}

    plan_id: Mapped[str] = mapped_column(
        ForeignKey("optim.plan.plan_id", ondelete="CASCADE"), primary_key=True
    )
    warehouse: Mapped[str] = mapped_column(String(32), primary_key=True)
    pattern: Mapped[str] = mapped_column(String(16), primary_key=True)
    shift: Mapped[str] = mapped_column(String(16), primary_key=True)
    workers: Mapped[int] = mapped_column(Integer)


class PlanDaily(Base):
    __tablename__ = "plan_daily"
    __table_args__ = {
        "schema": "optim",
        "comment": "Hours per warehouse, day and shift; recourse averaged over scenarios.",
    }

    plan_id: Mapped[str] = mapped_column(
        ForeignKey("optim.plan.plan_id", ondelete="CASCADE"), primary_key=True
    )
    warehouse: Mapped[str] = mapped_column(String(32), primary_key=True)
    date: Mapped[dt.date] = mapped_column(Date, primary_key=True)
    shift: Mapped[str] = mapped_column(String(16), primary_key=True)
    required: Mapped[float] = mapped_column(Float)
    rostered: Mapped[float] = mapped_column(Float)
    overtime: Mapped[float] = mapped_column(Float)
    temp: Mapped[float] = mapped_column(Float)
    unmet: Mapped[float] = mapped_column(Float)


class PlanEvaluation(Base):
    __tablename__ = "plan_evaluation"
    __table_args__ = {
        "schema": "optim",
        "comment": "Cost of a fixed roster against a demand set (scenarios or actuals).",
    }

    plan_id: Mapped[str] = mapped_column(
        ForeignKey("optim.plan.plan_id", ondelete="CASCADE"), primary_key=True
    )
    demand_set: Mapped[str] = mapped_column(String(32), primary_key=True)
    warehouse: Mapped[str] = mapped_column(String(32), primary_key=True, comment="or 'ALL'")
    n_scenarios: Mapped[int] = mapped_column(Integer)
    roster_cost: Mapped[float] = mapped_column(Float)
    overtime_cost: Mapped[float] = mapped_column(Float)
    temp_cost: Mapped[float] = mapped_column(Float)
    unmet_cost: Mapped[float] = mapped_column(Float)
    total_cost: Mapped[float] = mapped_column(Float)
    total_cost_p90: Mapped[float] = mapped_column(Float, comment="90th pct over scenarios")
    unmet_hours: Mapped[float] = mapped_column(Float, comment="Mean per scenario")
    idle_hours: Mapped[float] = mapped_column(Float, comment="Rostered but not needed")
    service_level: Mapped[float] = mapped_column(Float, comment="Share of hours covered")
