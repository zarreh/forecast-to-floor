---
title: "Exploratory analysis"
description: "Levels, growth, weekly profile and holiday effects in the Rohlik orders data."
---

# Exploratory analysis

These findings drive the backtest design and the feature set. Every figure is generated from the
database by `scripts/make_figures.py` (`make figures`).

## Levels and growth

<figure class="fig" markdown>
![Orders by warehouse](../assets/figures/weekly-orders-light.png#only-light){ loading=lazy }
![Orders by warehouse](../assets/figures/weekly-orders-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 1.** Weekly mean of daily orders (top) and year-on-year growth (bottom). Amber lines mark
Christmas Eve.
</figcaption>
</figure>

- **Sustained growth.** Every warehouse grows year on year: roughly 5–12% for the Czech
  warehouses and Budapest, 14–19% for Frankfurt, and over 50% for Munich in early 2024. Trees
  cannot extrapolate a trend, so the models predict a **level-normalised target** (orders divided
  by the recent level at the origin) rather than raw orders.
- **Annual seasonality.** Each year has a summer dip and a pre-Christmas peak; 2021 also carries
  a COVID-era spring high.
- **Scale differences.** Prague_1 is about 6× Frankfurt_1, so accuracy is compared with WMAPE and
  a pooled model needs scale-free features.

## Weekly profile

<figure class="fig" markdown>
![Day-of-week index](../assets/figures/dow-index-light.png#only-light){ loading=lazy }
![Day-of-week index](../assets/figures/dow-index-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 2.** Orders per weekday relative to each warehouse's mean. Munich_1 and Frankfurt_1 are
shown as closed on Sundays.
</figcaption>
</figure>

- Friday is the peak day everywhere (+6–11%).
- Munich and Frankfurt are **closed on Sundays**: Frankfurt never opens, and Munich opened on
  only three Sundays (July 2023). The test set omits closed days, which is why those two
  warehouses have 48 of 61 test rows.

## Missing days

| Warehouse | Missing days | Of which Sundays | 25 December |
| --- | ---: | ---: | ---: |
| Prague_1/2/3, Brno_1 | 4 | 1 | 4 |
| Budapest_1 | 42 | 12 | 4 |
| Munich_1 | 184 | 135 | 3 |
| Frankfurt_1 | 128 | 108 | 2 |

## Holiday and event effects

Effects are measured as orders divided by a centred 28-day rolling median, which separates the
day's effect from trend and seasonality.

<figure class="fig" markdown>
![Holiday and event effects](../assets/figures/holiday-effects-light.png#only-light){ loading=lazy }
![Holiday and event effects](../assets/figures/holiday-effects-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 3.** Mean ratio to the 28-day median by day type (left) and by named holiday (right).
</figcaption>
</figure>

| Day type | Days | Mean ratio |
| --- | ---: | ---: |
| Public holiday | 200 | 0.95 |
| Shops closed | 80 | 0.97 |
| Day **before** a holiday | 200 | 1.03 |
| Day **after** a holiday | 200 | 0.97 |
| Day before shops close | 80 | 0.94 |
| School holidays | 52 | 1.03 |
| Blackout (train only) | 7 | 0.79 |

Holiday effects depend on *which* holiday and on what sits next to it, so the features carry
holiday-name groups and distances to and from the nearest day off, not just a 0/1 flag.

### The Christmas run-up

<figure class="fig" markdown>
![The Christmas run-up](../assets/figures/christmas-runup-light.png#only-light){ loading=lazy }
![The Christmas run-up](../assets/figures/christmas-runup-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 4.** Orders around 25 December in Prague_1/2/3 and Brno_1, three years.
</figcaption>
</figure>

The run-up is the strongest event, and it is getting bigger: on 22–23 December the four Czech
warehouses ran about +18% above their median in 2021, +30% in 2022 and +50% in 2023, followed by
roughly −35% on Christmas Eve. New Year's Day averages 0.55 of the median. It is also where the
final model is weakest (see [Experiments](../forecast/experiments.md#where-it-still-struggles)).

## Train-only signals

`user_activity_2` correlates strongly with same-day orders (0.71–0.87), but it does not exist for
the test period. It may enter only as a value lagged to the forecast origin; see
[Leakage rules](leakage.md).

## The test window

The 61-day test window (16 March to 15 May 2024) contains Easter (Good Friday 29 March, Easter
Monday 1 April), Labour Day (1 May) and either Liberation Day (8 May, Czech warehouses) or
Ascension Day (9 May, German warehouses). Backtest origins were chosen so that several folds
cover spring holidays as well ([Methodology](../forecast/methodology.md#origins)).

!!! tip "Reproduce"
    `uv run python notebooks/01_eda.py` (or open it in Jupyter through jupytext) re-runs the
    exploration; `make figures` regenerates the figures above.
