"""Synthetic operations parameters, generated from ``configs/optim.yaml`` and recent volumes."""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml

from forecast_to_floor.data.load import COUNTRY_BY_CITY
from forecast_to_floor.settings import PROJECT_ROOT

DEFAULT_CONFIG = PROJECT_ROOT / "configs" / "optim.yaml"
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


@dataclass(frozen=True)
class OpsParams:
    """Synthetic operations parameters for the staffing model.

    Attributes:
        warehouses: Per-warehouse minutes per order, wage, headcount and temp caps.
        shifts: Shift names, start hours and workload shares.
        patterns: The 21 weekly roster patterns (5 of 7 days).
        pools: Warehouses that share a temp-agency pool.
        pool_caps: Temp hours per pool and shift.
        costs: Premiums, penalty, overtime limit and shift length.
    """

    warehouses: pd.DataFrame  # warehouse, country, minutes_per_order, hourly_wage, caps...
    shifts: pd.DataFrame  # shift, start_hour, share
    patterns: pd.DataFrame  # pattern, mon..sun (1 = works)
    pools: pd.DataFrame  # pool, warehouse
    pool_caps: pd.DataFrame  # pool, shift, temp_cap_hours
    costs: dict[str, float]

    def wh(self, warehouse: str) -> pd.Series:
        """Parameter row of one warehouse."""
        row = self.warehouses.set_index("warehouse").loc[warehouse]
        if not isinstance(row, pd.Series):
            raise KeyError(f"Duplicate warehouse {warehouse}")
        return row


def load_config(path: Path = DEFAULT_CONFIG) -> dict[str, Any]:
    """Read ``configs/optim.yaml``."""
    cfg: dict[str, Any] = yaml.safe_load(path.read_text())
    return cfg


def roster_patterns(working_days: int) -> pd.DataFrame:
    """Every way to work ``working_days`` of 7 days.

    Returns:
        One row per pattern (for example ``off_sasu``) with a 0/1 column per weekday.
    """
    rows = []
    for on in itertools.combinations(range(7), working_days):
        off = "".join(DAYS[d][:2] for d in range(7) if d not in on)
        rows.append({"pattern": f"off_{off}", **{DAYS[d]: int(d in on) for d in range(7)}})
    return pd.DataFrame(rows)


def generate(recent_orders: pd.DataFrame, cfg: dict[str, Any] | None = None) -> OpsParams:
    """Build parameters for every warehouse in ``recent_orders`` (warehouse, date, orders)."""
    cfg = cfg or load_config()
    rng = np.random.default_rng(cfg["seed"])
    labour, cap, costs = cfg["labour"], cfg["capacity"], cfg["costs"]
    shifts = pd.DataFrame(cfg["shifts"])
    if not math.isclose(shifts["share"].sum(), 1.0):
        raise ValueError("Shift shares must sum to 1")

    mean_orders = recent_orders.groupby("warehouse")["orders"].mean().sort_index()
    rows = []
    for wh, orders in mean_orders.items():
        country = COUNTRY_BY_CITY[str(wh).split("_")[0]]
        mpo = float(rng.uniform(*labour["minutes_per_order"]))
        wage = cfg["hourly_wage_eur"][country] * float(
            rng.uniform(1 - cfg["wage_noise"], 1 + cfg["wage_noise"])
        )
        paid_hours = orders * mpo / 60 / labour["utilisation"]
        workers_per_day = paid_hours / labour["shift_hours"]
        rows.append(
            {
                "warehouse": wh,
                "country": country,
                "minutes_per_order": round(mpo, 2),
                "hourly_wage": round(wage, 2),
                "avg_daily_orders": round(float(orders), 1),
                "max_headcount": math.ceil(cap["headcount_factor"] * workers_per_day * 7 / 5),
                "min_staff_per_shift": cap["min_staff_per_shift"],
                **{
                    f"temp_cap_{s}": round(cap["temp_share"] * paid_hours * share, 1)
                    for s, share in zip(shifts["shift"], shifts["share"], strict=True)
                },
            }
        )
    warehouses = pd.DataFrame(rows)

    pool_rows, cap_rows = [], []
    for pool in cfg.get("temp_pools", []):
        members = [w for w in pool["warehouses"] if w in set(warehouses["warehouse"])]
        pool_rows += [{"pool": pool["pool"], "warehouse": w} for w in members]
        for s in shifts["shift"]:
            total = warehouses.loc[warehouses["warehouse"].isin(members), f"temp_cap_{s}"].sum()
            cap_rows.append(
                {
                    "pool": pool["pool"],
                    "shift": s,
                    "temp_cap_hours": round(pool["share_of_sum"] * total, 1),
                }
            )
    return OpsParams(
        warehouses=warehouses,
        shifts=shifts,
        patterns=roster_patterns(cfg["working_days_per_week"]),
        pools=pd.DataFrame(pool_rows, columns=["pool", "warehouse"]),
        pool_caps=pd.DataFrame(cap_rows, columns=["pool", "shift", "temp_cap_hours"]),
        costs={
            **{k: float(v) for k, v in costs.items()},
            **{
                "utilisation": float(labour["utilisation"]),
                "shift_hours": float(labour["shift_hours"]),
            },
        },
    )


def required_hours(orders: pd.DataFrame, params: OpsParams) -> pd.DataFrame:
    """Paid labour hours needed per warehouse, date and shift for an orders frame.

    ``orders`` has ``warehouse, date, orders`` and optionally a ``scenario`` column.
    """
    wh = params.warehouses.set_index("warehouse")
    base = orders.assign(
        hours=lambda d: (
            d["orders"]
            * d["warehouse"].map(wh["minutes_per_order"])
            / 60
            / params.costs["utilisation"]
        )
    )
    out = base.merge(params.shifts[["shift", "share"]], how="cross")
    out["required_hours"] = out["hours"] * out["share"]
    keep = [c for c in ["scenario", "warehouse", "date", "shift", "required_hours"] if c in out]
    return out[keep]
