---
title: "Models"
description: "The five model families, why each is in, how it is configured and where it fails."
---

# Models

Five families were compared on identical backtests, plus tuned variants and ensembles. The
registry lives in `forecast_to_floor.forecast.models`; every model implements a single method,
`fit_predict(ctx) -> yhat`, so the runner cannot tell them apart.

| Family | Scope | Target | Library |
| --- | --- | --- | --- |
| **LightGBM** | global, direct multi-horizon | orders / level | `lightgbm` |
| **XGBoost** | global, direct multi-horizon | orders / level | `xgboost` |
| **AutoARIMA + regressors** | one model per warehouse | log orders | `statsforecast` |
| **Prophet** | one model per warehouse | log orders | `prophet` |
| **Temporal Fusion Transformer** | one global model, one fit per origin | orders, robust-scaled | `neuralforecast` |

## Gradient-boosted trees: LightGBM and XGBoost

**Why.** One global model borrows strength across warehouses, handles holidays through explicit
features and trains in seconds. They are the main models of the project.

**Configuration.** Defaults: learning rate 0.03, 1,200 trees, 31 leaves (LightGBM) or depth 6
(XGBoost), 80% row and column subsampling, an L2 objective, 8 threads, seed 42. The feature set and
target are described in [Features](features.md). After tuning:

| Setting | LightGBM tuned | XGBoost tuned |
| --- | --- | --- |
| Trials (Optuna TPE, median pruner) | 32 | 40 |
| Objective | Huber (α = 0.064), level-weighted | squared error |
| Target | log-ratio | log-ratio |
| Trees · learning rate | 1,700 · 0.075 | 3,000 · 0.055 |
| Leaves / depth | 21 leaves | depth 5 |
| Sub-origin stride | 5 days | 10 days |
| Recency half-life | 730 days | none |
| Round 5 additions (final model) | `trend` group; seeds 42 and 1 | `young` group (age + trend); seeds 42 and 1 |

**Strengths.** Best accuracy per second, easy to explain
([Explainability](explainability.md)), robust on regular days.
**Weaknesses.** Cannot extrapolate (hence the ratio target), and they **under-forecast the
pre-Christmas rush** because few training examples cover each holiday constellation.

## AutoARIMA with regressors

**Why.** The classical baseline: weekly seasonality (`season_length=7`) with known-ahead
regressors (holiday and closure flags, Christmas and Easter windows, two annual Fourier pairs) on
log orders, restricted to the last 730 days.
**Strengths.** Cheap, interpretable, decent on mature warehouses (5.97% on confirm).
**Weaknesses.** Per-series models cannot share information; errors are large and unstable on the
tuning origins (8.48% ± 3.23, worst origin 15.5%).

## Prophet

**Why.** A strong default for calendar-driven series: named holidays with a one-day window either
side, closure and school-holiday regressors, weekly seasonality, yearly seasonality of order 10.
**A bug worth remembering.** Prophet first scored 15%: for warehouses with under a year of history
the yearly seasonality extrapolated wildly (Munich +477% in one window). It is now switched off
below 400 days of history.
**Weaknesses.** Worst of the five (8.72% tuning, 7.00% confirm) and blind to level shifts.

## Temporal Fusion Transformer

**Why.** A different inductive bias than trees: an attention-based sequence model that errs in
the *opposite direction* to the GBMs (it over-forecasts by +0.9% while they under-forecast),
which is exactly what an ensemble wants.

| Setting | Value |
| --- | --- |
| Horizon · look-back | 61 days · 182 days |
| Hidden size · heads · dropout | 64 · 4 · 0.1 |
| Training | 800 steps, learning rate 1e-3, batch size 7, 256 windows per batch |
| Scaling | robust, per series |
| Future-known inputs | holiday / closure flags, Christmas and Easter windows, day-of-week and annual Fourier terms |
| Round 5 variant (`holiday_ahead`) | adds the next-day-off descriptors as future inputs: days to it, shops closed, length of the break, holiday group |
| History-only input | `user_activity_2` |
| Fits | one per origin (the model forecasts exactly h days ahead) |

**Cost.** About 4 minutes per origin on a laptop GPU: 28 minutes for the seven tuning origins,
12 minutes for the three confirm origins. The Round 5 variant with next-day-off inputs takes
about 47 and 20 minutes. With the GPU to itself, a one-year look-back finished in Round 5, but it
took several times longer and was worse (6.00% against 5.83% tuning).

**Weaknesses.** Slow, noisier than trees on regular days (6.35% tuning for Round 1, 5.83% with the
next-day-off inputs), and hard to tune within the budget. The final ensemble averages both TFT
variants.

## Ensembles

Ensembles combine stored backtest predictions, not models: members are referenced as
`round:setup` and read from `forecast.backtest_prediction`, which makes them free to evaluate.
Weights come from `mean` (equal), `family_mean` (each model family gets an equal share, split
equally across its runs, so two seeds of one model do not count double), `inverse_wmape` or
`optimized` (minimise WMAPE under a simplex constraint, using SciPy). On the tuning split the weights of each origin are fitted on the
*other* tuning origins (leave-one-origin-out); confirm and the final forecast use weights fitted
on all tuning origins. The final ensemble uses `family_mean`: a third each for LightGBM (two
seeds), XGBoost (two seeds) and the TFT (two variants). Optimised weights overfit with only seven
origins ([Experiments](experiments.md#round-5-targeted-fixes)).
