---
title: "Glossary"
description: "Terms and abbreviations used across the documentation."
---

# Glossary

Hover any abbreviation in the text to see its meaning; this page collects the project's own
vocabulary.

Origin
:   The last observed day of a backtest or forecast. A model sees data up to and including it and
    forecasts the following 61 days.

Tuning origins
:   The 7 origins used for every development decision: features, hyper-parameters, ensemble weights.

Confirm origins
:   The 3 held-back origins, scored only to check that the chosen setup holds up.

Test period
:   The Kaggle window 2024-03-16 to 2024-05-15. Never used for tuning or selection; forecast once.

WMAPE
:   Weighted mean absolute percentage error, $\sum|\hat y - y| / \sum y$. The project's main metric.

MAPE
:   Mean absolute percentage error, $\frac{1}{n}\sum |\hat y - y|/y$. The Kaggle metric; reported
    for parity.

Bias
:   $\sum(\hat y - y)/\sum y$. Positive means the forecast is too high.

Level-normalised target
:   Orders divided by the mean of the last 14 days at the origin, so a global tree model can
    forecast warehouses of different size and a growing series.

Direct multi-horizon
:   One model predicts any horizon from 1 to 61 days, with the horizon as a feature, instead of
    recursing one day at a time.

Setup
:   A named model configuration, identified as `round:setup` (for example
    `r4_ensembles:ens_gbm_tft_mean`).

Scenario
:   One sampled path of demand, produced by the residual error model.

VSS
:   Value of the stochastic solution: expected out-of-sample cost of the deterministic plan minus
    that of the stochastic plan.

Recourse
:   Decisions taken after demand is known: overtime, temp-agency hours, unmet hours.

Roster pattern
:   One of the 21 ways to work 5 of 7 days, named by the days off (`off_sasu`).

Out-of-sample (`oos`) evaluation
:   Pricing a frozen roster against scenarios the optimiser never saw (and, for backtests, against
    actual orders).

Scope guard
:   The classifier step that refuses off-topic questions before the agent spends any budget.
