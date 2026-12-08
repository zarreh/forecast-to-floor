---
title: "Final forecast"
description: "The equal-weight ensemble refitted on all history and its forecast for the Kaggle test period."
---

# Final forecast

The selected setup, the equal-weight ensemble of tuned LightGBM, tuned XGBoost and the TFT, was
refitted on all history up to **2024-03-15** and forecast the 397 rows of the Kaggle test period
(16 March to 15 May 2024). Bands come from the error model fitted on the same ensemble's
backtests ([Uncertainty](uncertainty.md)).

```bash
uv run f2f forecast final r4_ensembles:ens_gbm_tft_mean   # writes forecast.final_run / final_forecast
uv run f2f forecast submit                                 # late-submit to Kaggle, store the score
```

<figure class="fig" markdown>
![Final forecast for the Kaggle test period](../assets/figures/final-forecast-light.png#only-light){ loading=lazy }
![Final forecast for the Kaggle test period](../assets/figures/final-forecast-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 17.** Last 120 days of actual orders, the forecast and its 80% interval (P10–P90) per
warehouse. Amber lines are holidays; the shaded area is the test period.
</figcaption>
</figure>

| Warehouse | Forecast orders (61 days) | 80% interval of the total | Interval width |
| --- | ---: | ---: | ---: |
| Prague_1 | 605,856 | 548,011 – 672,959 | 20.6% |
| Brno_1 | 538,946 | 486,595 – 595,641 | 20.2% |
| Budapest_1 | 384,073 | 346,244 – 423,682 | 20.2% |
| Prague_2 | 363,394 | 328,561 – 401,624 | 20.1% |
| Prague_3 | 327,133 | 295,913 – 362,160 | 20.3% |
| Munich_1 | 288,598 | 261,863 – 319,007 | 19.8% |
| Frankfurt_1 | 89,069 | 80,461 – 98,708 | 20.4% |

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
    4.76% MAPE on the confirm origins (5.91% on the tuning origins); the competition's private
    leaderboard winner scored 3.60% and the top eight 3.60–3.98%. Until the submission is scored,
    treat 4.7–5.9% as a range of plausible outcomes, not a result.
