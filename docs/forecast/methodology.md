---
title: "Methodology"
description: "Rolling-origin backtests, tuning and confirm origins, leakage protection and metric definitions."
---

# Methodology

Every model is judged the same way: a **rolling-origin backtest** over the training period that
mimics the real task, forecasting the next 61 days from everything known today.

## Origins

An *origin* is the last observed day. The model sees history up to and including it and forecasts
every open day in the following 61 days. The windows are set in `configs/backtest.yaml`.

<figure class="fig" markdown>
![Rolling-origin backtest design](../assets/figures/origin-timeline-light.png#only-light){ loading=lazy }
![Rolling-origin backtest design](../assets/figures/origin-timeline-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 5.** Ten origins: seven *tuning* origins drive every development decision, three
*confirm* origins are held back. The Kaggle test period is forecast once, at the end.
</figcaption>
</figure>

| Origin | Window | Split | Why |
| --- | --- | --- | --- |
| 2022-03-15 | Mar–May 2022 | tuning | spring + Easter 2022 |
| 2022-05-15 | May–Jul 2022 | tuning | |
| 2022-09-15 | Sep–Nov 2022 | tuning | autumn 2022 slowdown |
| 2022-11-15 | Nov 2022–Jan 2023 | tuning | Christmas 2022 |
| 2023-05-15 | May–Jul 2023 | tuning | |
| 2023-07-15 | Jul–Sep 2023 | tuning | |
| 2023-09-15 | Sep–Nov 2023 | tuning | |
| **2023-03-15** | Mar–May 2023 | **confirm** | same season as the test window (Easter 2023) |
| **2023-11-15** | Nov 2023–Jan 2024 | **confirm** | Christmas 2023 |
| **2024-01-14** | Jan–Mar 2024 | **confirm** | the most recent 61 days of train |

- **Tuning origins** drive feature choices, hyper-parameters (Optuna) and ensemble weights.
- **Confirm origins** are scored only to check that the chosen setup holds up. They are never used
  to pick between setups; if one were, they would turn into a second tuning set.
- A warehouse is scored at an origin only once it has at least 90 days of history, which drops
  Frankfurt_1 from the two spring 2022 origins.

```mermaid
sequenceDiagram
    autonumber
    participant R as Runner
    participant P as Panel
    participant M as Model
    participant S as Store
    loop for every origin
        R->>P: context(cutoff, targets)
        P-->>R: history ≤ cutoff, calendar (train-only masked), target keys
        R->>M: fit_predict(context)
        M-->>R: yhat per target row
        R->>R: validate: one finite prediction per target
        R->>S: predictions, metrics, MLflow run
    end
```

## Leakage protection

The model receives only a `ForecastContext`; nothing else crosses the boundary. The rules are in
[Leakage rules](../data/leakage.md), and unit tests assert that no model sees data after its
origin.

## Metrics { #metrics }

| Metric | Definition | Role |
| --- | --- | --- |
| **WMAPE** | $\displaystyle \frac{\sum_i \lvert \hat y_i - y_i \rvert}{\sum_i y_i}$ | main metric: selection and tuning |
| **Bias** | $\displaystyle \frac{\sum_i (\hat y_i - y_i)}{\sum_i y_i}$ | systematic over- (positive) or under-forecasting |
| **MAPE** | $\displaystyle \frac{1}{n}\sum_i \frac{\lvert \hat y_i - y_i \rvert}{y_i}$ | the Kaggle metric, reported for parity |

!!! info "Why WMAPE and not MAPE?"
    **Kaggle scores MAPE; this project optimises and selects on WMAPE, and reports both.** MAPE
    weighs a 10% miss on a 1,500-order day (Frankfurt) the same as on a 10,000-order day
    (Prague_1) and explodes on small denominators. WMAPE weighs errors by volume, which is also
    what staffing cares about: hours follow orders, not percentages. On these data the two track
    each other closely (the final ensemble: 4.64% WMAPE and 4.63% MAPE on the confirm origins),
    so the choice does not change the ranking in practice.

Headline numbers per setup:

- `wmape_mean ± wmape_std`: the average over origins, so each period counts once; the spread
  shows **stability over time**;
- `wmape_worst`: the worst origin; `wmape_pooled`: all rows pooled;
- **breakdowns** by warehouse, horizon week (1–9), day of week, day type (holiday, shops closed,
  pre-holiday, post-holiday, regular), origin and month.

## Reference points

| Reference | Score |
| --- | --- |
| Same-weekday mean of the last four weeks, all 10 origins | 7.1% WMAPE (about 16% on holidays and pre-holiday days) |
| Kaggle private leaderboard, winner | 3.60% MAPE |
| Kaggle private leaderboard, top eight | 3.60–3.98% MAPE |
| This project's final ensemble, confirm origins | 4.63% MAPE (4.64% WMAPE) |
| This project's final ensemble, tuning origins | 5.47% MAPE (4.90% WMAPE) |

The last two rows are backtest *estimates*. They are not comparable one-to-one with a
leaderboard score: different periods, and the test window has its own mix of holidays. The
actual test score arrives with the Kaggle late submission, which is still pending.
