---
title: "Final forecast"
description: "The equal-weight ensemble refitted on all history and its forecast for the Kaggle test period."
---

# Final forecast

The selected setup, the Round 5 ensemble that gives a third each to LightGBM (two seeds),
XGBoost (two seeds) and the TFT (two variants), was refitted on all history up to **2024-03-15** and forecast the 397 rows of the Kaggle test period
(16 March to 15 May 2024). Bands come from the error model fitted on the same ensemble's
backtests ([Uncertainty](uncertainty.md)).

```bash
uv run f2f forecast final r5_ensembles:r5_gbm_tft_both --run-name final_v2  # forecast.final_run / final_forecast
uv run f2f forecast explain                                # re-explain a stored run (final does it already)
uv run f2f forecast submit                                 # late-submit the latest run, store the score
```

Each forecast day is also split into what drove it: the recent level, the tree models' feature
families and the TFT's share, in orders and adding up exactly to the forecast
([Explainability](explainability.md#why-this-forecast-shap)).

<figure class="fig" markdown>
![Final forecast for the Kaggle test period](../assets/figures/final-forecast-light.png#only-light){ loading=lazy }
![Final forecast for the Kaggle test period](../assets/figures/final-forecast-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 19.** Last 120 days of actual orders, the forecast and its 80% interval (P10–P90) per
warehouse. Amber lines are holidays; the shaded area is the test period.
</figcaption>
</figure>

| Warehouse | Forecast orders (61 days) | 80% interval of the total | Interval width |
| --- | ---: | ---: | ---: |
| Prague_1 | 608,134 | 553,028 – 672,894 | 19.7% |
| Brno_1 | 542,789 | 492,308 – 597,515 | 19.4% |
| Budapest_1 | 383,484 | 347,691 – 420,899 | 19.1% |
| Prague_2 | 365,844 | 332,630 – 402,144 | 19.0% |
| Prague_3 | 329,156 | 299,256 – 362,595 | 19.2% |
| Munich_1 | 288,925 | 263,406 – 317,989 | 18.8% |
| Frankfurt_1 | 89,197 | 80,967 – 98,391 | 19.5% |

The Round 4 forecast (run `final`) is within 1% of these totals for every warehouse.

Interval widths are the average of daily (P90 − P10) / forecast, and the totals are sums of daily
percentiles, so they overstate the width of a true total-period interval.

## What the forecast shows

- **The weekly pattern is reproduced**: Friday peaks and weekend troughs, with the holidays in the
  window (Easter on 29 March and 1 April, Labour Day on 1 May, and 8–9 May) marked in amber.
- **Munich's weekly pattern is the most pronounced** (it is closed on Sundays and its Saturday
  index is 1.16), and its interval sits on the weekly peaks and troughs rather than a flat band.
- **Closed days are not forecast.** The test set omits them, so Munich and Frankfurt have 48 rows.

## Status of the score

!!! info "Kaggle late submission: pending"
    `f2f forecast submit` records the public and private MAPE in `forecast.final_run`. Both are
    empty today, so the dashboard shows *Pending*. The backtest estimate for the same ensemble is
    4.63% MAPE on the confirm origins (5.47% on the tuning origins); the competition's private
    leaderboard winner scored 3.60% and the top eight 3.60–3.98%. Until the submission is scored,
    treat 4.6–5.5% as a range of plausible outcomes, not a result.
