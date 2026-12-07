# Evaluation design

Every model in this project is judged the same way: a **rolling-origin backtest** over the
training period that mimics the real task (forecast the next 61 days from everything known today).

## Origins

An *origin* is the last observed day. The model sees history up to and including that day and
forecasts every open day in the following 61 days. The windows are set in
`configs/backtest.yaml`:

| Origin | Window | Split | Why |
| --- | --- | --- | --- |
| 2022-03-15 | Mar–May 2022 | tuning | spring + Easter 2022 |
| 2022-05-15 | May–Jul 2022 | tuning | |
| 2022-09-15 | Sep–Nov 2022 | tuning | |
| 2022-11-15 | Nov 2022–Jan 2023 | tuning | Christmas 2022 |
| 2023-05-15 | May–Jul 2023 | tuning | |
| 2023-07-15 | Jul–Sep 2023 | tuning | |
| 2023-09-15 | Sep–Nov 2023 | tuning | |
| **2023-03-15** | Mar–May 2023 | **confirm** | same season as the test window (Easter 2023) |
| **2023-11-15** | Nov 2023–Jan 2024 | **confirm** | Christmas 2023 |
| **2024-01-14** | Jan–Mar 2024 | **confirm** | the most recent 61 days |

- **Tuning origins** drive every development decision: feature choices, hyper-parameters
  (Optuna) and ensemble weights.
- **Confirm origins** are scored only to check that the chosen setup holds up. They are never
  used to pick between setups.
- **The Kaggle test period is not part of any backtest.** It is forecast once, at the end, from
  the 2024-03-15 origin, and scored by a Kaggle late submission.

A warehouse is scored at an origin only once it has at least 90 days of history, which drops
Frankfurt_1 from the two spring 2022 origins.

## Leakage protection

Models receive a `ForecastContext` built by `Panel.context(cutoff, targets)`:

- `history`: orders and user activity **up to the cutoff only**;
- `calendar`: every date, with **train-only columns masked after the cutoff** (see
  [Leakage rules](../data/leakage.md));
- `targets`: warehouse and date keys to forecast, **without** the actual orders.

The runner then checks that the output has exactly one finite prediction per target. Unit
tests assert that no model sees data after its origin.

## Metrics

| Metric | Definition | Role |
| --- | --- | --- |
| **WMAPE** | Σ\|ŷ − y\| / Σy | main metric |
| **Bias** | Σ(ŷ − y) / Σy | systematic over- or under-forecasting (positive means over) |
| MAPE | mean(\|ŷ − y\| / y) | Kaggle metric, for parity |

Headline numbers per setup:

- `wmape_mean ± wmape_std`: average over origins, so each period counts once; the spread shows
  **stability over time**;
- `wmape_worst`: the worst origin;
- `wmape_pooled`: all rows pooled.

Breakdowns: **warehouse**, **horizon week** (1–9), **day of week**, **day type** (holiday,
shops closed, pre-holiday, post-holiday, regular) and **origin**.

## Reference point

A same-weekday mean of the last four weeks scores **7.1% WMAPE** across all 10 origins. That
rises to about 16% on holidays and pre-holiday days, which is where the features need to earn
their keep.
