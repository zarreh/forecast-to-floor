---
title: "Leakage rules"
description: "Which columns are known ahead of a forecast origin and how the backtester enforces it."
---

# Leakage rules

A forecast made on day *t* may use only what is known on day *t*. The competition files mix
columns that are **known ahead** (they appear in the test set) with columns that are only
**observed after the fact** (they exist only in train). Treating the second kind as a future
covariate is the classic way to get a beautiful backtest and a useless model.

| Column | Known ahead? | Allowed use |
| --- | :---: | --- |
| `holiday`, `holiday_name` | :material-check-circle:{ .twemoji } | Future covariate |
| `shops_closed` | :material-check-circle: | Future covariate |
| `school_holidays`, `winter_school_holidays` | :material-check-circle: | Future covariate |
| `user_activity_1`, `user_activity_2` | :material-close-circle: | Lagged, as of the forecast origin only |
| `mov_change` | :material-close-circle: | Lagged, as of the forecast origin only |
| `precipitation`, `snow` | :material-close-circle: | Lagged, as of the forecast origin only |
| `shutdown`, `mini_shutdown`, `blackout`, `frankfurt_shutdown`, `warehouse_limited` | :material-close-circle: | Cleaning / outlier flags for history only |

## What a model may see at an origin

```mermaid
flowchart TB
    subgraph PAST["Up to and including the origin"]
        O[Orders]
        UA["User activity,<br/>weather, MOV change"]
        FL["Disruption flags<br/>(for cleaning only)"]
    end
    subgraph FUTURE["After the origin"]
        CAL["Calendar: holidays,<br/>school holidays, closures"]
        TGT["Target keys<br/>warehouse × date"]
    end
    PAST --> M[Model fit and features]
    CAL --> M
    TGT -. "keys only, no orders" .-> M
    M --> P[Forecast for every target row]
    X["Train-only columns<br/>after the origin"] -. "masked to NULL" .-> M
```

## How it is enforced

Models receive a `ForecastContext` built by `Panel.context(cutoff, targets)`
([API](../reference/forecast.md)):

- `history`: orders and user activity **up to the cutoff only**;
- `calendar`: every date, with **train-only columns masked after the cutoff**;
- `targets`: warehouse and date keys to forecast, **without** the actual orders.

In `core.calendar`, the train-only columns are `NULL` for future dates, so a feature that relies
on them fails loudly instead of leaking. The runner then checks that the output has exactly one
finite prediction per target, and unit tests assert that no model sees data after its origin and
that a training row built at sub-origin *o* equals a prediction made with cutoff *o*
([Testing](../engineering/testing.md)).

!!! note "Two more rules that follow from this"
    - **The Kaggle test period never enters a backtest** and is never used for tuning or model
      selection. It is forecast once, at the end.
    - **Confirm origins are never used to choose** between setups; they only check that the choice
      holds ([Methodology](../forecast/methodology.md#origins)).
