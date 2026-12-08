---
title: "Features"
description: "Direct multi-horizon rows, the level-normalised target and the seven feature groups."
---

# Features

The main models are **direct multi-horizon** models: one global model (all warehouses, all
horizons) predicts orders for any day 1–61 days after an origin, with the horizon as an input.
Code: `forecast_to_floor.forecast.features` ([API](../reference/forecast.md#feature-builder)).

```mermaid
flowchart LR
    H["History ≤ origin<br/>orders, user activity"] --> B["Feature<br/>builder"]
    C["Calendar<br/>known-ahead flags"] --> B
    B --> TR["Training rows<br/>sub-origins every 3 days<br/>≈ 117k rows"]
    B --> PR["Prediction rows<br/>real cutoff"]
    TR --> G["Global GBM<br/>target = orders / level"]
    PR --> G
    G --> INV["× level at origin<br/>= orders"]
```

## Rows

Each row is a triple *(warehouse, origin o, target date d)* with horizon *h = d − o*.

- **Training rows** come from historical sub-origins inside the history: every `origin_stride`
  days (3 by default, so origins fall on every weekday), each paired with the next 61 observed days
  up to the cutoff. One origin gives about 117k rows.
- **Prediction rows** use the real cutoff as the origin.

Each row's history features look back from its **own** origin only. A unit test checks that a
training row built at sub-origin *o* is identical to a prediction made with cutoff *o*.

## Target { #target }

By default the target is the **level-normalised ratio** $\text{orders}[d] / \text{level}(o)$ where
the level is the 14-day mean at the origin. This

- makes the problem scale-free across warehouses (Frankfurt is about 6× smaller than Prague_1);
- lets trees forecast a growing series, which they cannot extrapolate in raw units.

`log_ratio`, `raw` and `log` are available for ablations; the raw target is a trap on this data
([Experiments](experiments.md#round-2-ablations)).

## Feature groups

Each group can be switched off independently (`FeatureConfig.groups`) for ablations.

| Group | Features | Built from |
| --- | --- | --- |
| *(always)* | `horizon` | |
| `calendar` | day of week, day of month, month, ISO week, days to month end, annual Fourier terms (k = 1..3) | target date |
| `holiday` | holiday, shops closed and school-holiday flags; holiday group (Easter, Christmas, Whitsun…); days to next and since previous day off; off-day counts in the 1 and 3 days before and after; days from Easter Sunday and from Christmas Eve | target date, known-ahead columns only |
| `history` | 7/28/91-day level ratios, 28-day CV, 28-day trend, last-day ratio, same-weekday mean of the last 4 and 8 weeks, origin weekday | orders up to the origin |
| `yoy` | orders on the same weekday 52 and 104 weeks earlier (raw and 3-day smoothed) relative to the level back then, and year-on-year level growth | orders up to the origin |
| `user_activity` | 7- vs 28-day momentum of both activity signals, activity per order relative to its 91-day mean | lagged, up to the origin |
| `static` | warehouse, country | |

## Cleaning and weighting

- Training targets on days flagged as disrupted (`shutdown`, `mini_shutdown`, `blackout`,
  `frankfurt_shutdown`) are dropped by default. Those flags are observed after the fact, so they
  can clean history but cannot predict the future.
- Optional recency weights (`recency_halflife_days`) give recent rows more influence; the tuned
  LightGBM uses a 730-day half-life.
- Optional level weights (`weight_by_level`) multiply each row's weight by the origin level. With
  a ratio target and an L1 loss this minimises $\sum |\hat y - y|$ in orders, i.e. WMAPE.

## Features for the other families

ARIMA, Prophet and the TFT cannot use the lag-style GBM features; they share a compact set of
**known-ahead regressors**: holiday, shops-closed and school-holiday flags, the days next to a day
off, a Christmas-rush window (the three days before Christmas Eve), Christmas Eve, New Year's Day and an Easter window (Maundy Thursday to Easter Monday),
plus day-of-week and annual Fourier terms. The TFT additionally sees `user_activity_2` as a
history-only input.
