# Exploratory analysis

Reproduce with `uv run python notebooks/01_eda.py` (or open it in Jupyter through jupytext).
These findings drive the backtest design and the feature set.

## Levels and growth

![Weekly mean of daily orders](../assets/eda/levels.png)

- **Sustained growth.** Every warehouse grows year on year: roughly 5–12% for the Czech
  warehouses and Budapest, about 14–19% for Frankfurt, and 50%+ for Munich in early 2024.
  Gradient-boosted trees cannot extrapolate a trend, so the models predict a
  **level-normalised target** (orders ÷ recent level at the origin) rather than raw orders.
- **Annual seasonality.** Each year has a summer dip and a pre-Christmas peak. 2021 also carries
  a COVID-era spring high.
- **Scale differences.** Prague_1 is about 6× Frankfurt_1, which is why WMAPE is the main metric
  and a pooled model needs scale-free features.

## Weekly profile

![Day-of-week index](../assets/eda/dow_index.png)

- Friday is the peak day everywhere (+6–11%).
- Munich and Frankfurt are **closed on Sundays**: Frankfurt never opens, and Munich opened on
  only three Sundays (July 2023). The test set omits the closed days, so Munich and Frankfurt
  have 48 of 61 test rows.

## Missing days

| Warehouse | Missing days | Of which Sundays | 25 December |
| --- | ---: | ---: | ---: |
| Prague_1/2/3, Brno_1 | 4 | 1 | 4 |
| Budapest_1 | 42 | 12 | 4 |
| Munich_1 | 184 | 135 | 3 |
| Frankfurt_1 | 128 | 108 | 2 |

Missing days are closures (public holidays, Sundays), not data errors. Models train only on open
days, and features that look back "*n* days" are computed on the calendar, not on row offsets.

## Holiday and event effects

Effects are measured as orders divided by a centred 28-day rolling median:

| Day type | Days | Mean ratio |
| --- | ---: | ---: |
| Public holiday | 200 | 0.95 |
| Shops closed | 80 | 0.97 |
| Day **before** a holiday | 200 | 1.03 |
| Day **after** a holiday | 200 | 0.97 |
| Day before shops close | 80 | 0.94 |
| School holidays | 52 | 1.03 |
| Blackout (train only) | 7 | 0.79 |

![Christmas run-up](../assets/eda/christmas.png)

- The **Christmas run-up** is the strongest event: +30–40% on 22–23 December in recent years,
  then −30% on Christmas Eve.
- **New Year's Day** is about −50% in Prague and Brno.
- Holiday effects depend on the specific holiday and on what is next to it, so the features
  include holiday-name groups and distance to and from the nearest holiday, not just a 0/1 flag.

## Train-only signals

`user_activity_2` correlates strongly with same-day orders (0.71–0.87). It is not available for
the test period, so it may enter only as a lagged value known at the forecast origin (see
[Leakage rules](leakage.md)).

## The test window

The 61-day test window (2024-03-16 to 2024-05-15) contains Easter (Good Friday on 29 March,
Easter Monday on 1 April), Labour Day (1 May), and either Liberation Day (8 May, Czech
warehouses) or Ascension Day (9 May, German warehouses). **Backtest origins are chosen so that
several folds cover spring holidays** as well.
