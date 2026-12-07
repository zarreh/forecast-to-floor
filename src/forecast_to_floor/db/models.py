"""SQLAlchemy table definitions for the curated ``core`` schema.

``raw`` holds the competition CSVs as landed (written by the loader). ``core`` is the typed,
cleaned layer everything downstream reads. Later phases add tables to ``forecast``, ``optim``
and ``app`` through new Alembic migrations.
"""

from __future__ import annotations

import datetime as dt

from sqlalchemy import Boolean, Date, Float, ForeignKey, Integer, MetaData, String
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
