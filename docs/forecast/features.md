# Features

The main models are **direct multi-horizon** models: one global model (all warehouses, all
horizons) predicts orders for any day 1–61 days after an origin, with the horizon as an input
feature. Code: `forecast_to_floor.forecast.features`.

## Rows

Each row is a triple *(warehouse, origin o, target date d)* with horizon *h = d − o*.

- **Training rows** come from historical sub-origins inside the history: every
  `origin_stride` days (3 by default, so origins fall on every weekday), each paired with the
  next 61 observed days up to the cutoff. One origin gives about 117k rows.
- **Prediction rows** use the real cutoff as the origin.

Each row's history features look back from its **own** origin only. A unit test checks that a
training row built at sub-origin *o* is identical to a prediction made with cutoff *o*.

## Target

By default the target is `orders[d] / level(o)`, where `level` is the 14-day mean at the origin.
This makes the problem scale-free across warehouses (Frankfurt is about 6× smaller than Prague)
and lets trees forecast a growing series, which they cannot extrapolate in raw units.
`log_ratio`, `raw` and `log` are available for ablations.

## Feature groups

Each group can be switched off independently (`FeatureConfig.groups`) for ablations.

| Group | Features | Built from |
| --- | --- | --- |
| *(always)* | `horizon` | |
| `calendar` | day of week, day of month, month, ISO week, days to month end, annual Fourier terms (k = 1..3) | target date |
| `holiday` | holiday, shops closed and school-holiday flags; holiday group (Easter, Christmas, Whitsun…); days to next and since previous day off; off-day counts in the 1 and 3 days before and after; days from Easter Sunday; days from Christmas Eve | target date, known-ahead columns only |
| `history` | 7/28/91-day level ratios, 28-day CV, 28-day trend, last-day ratio, same-weekday mean of the last 4 and 8 weeks, origin weekday | orders up to the origin |
| `yoy` | orders on the same weekday 52 and 104 weeks earlier (raw and 3-day smoothed) relative to the level back then, and year-on-year level growth | orders up to the origin |
| `user_activity` | 7- vs 28-day momentum of both activity signals, activity per order relative to its 91-day mean | lagged, up to the origin |
| `static` | warehouse, country | |

## Cleaning

Training targets on days flagged as disrupted (`shutdown`, `mini_shutdown`, `blackout`,
`frankfurt_shutdown`) are dropped by default. Those flags are observed after the fact, so they
can clean history but cannot predict the future. Optional recency weights
(`recency_halflife_days`) give recent rows more influence.
