---
title: "API reference"
description: "Generated reference for the public modules of the forecast_to_floor package."
---

# API reference

Generated from the docstrings of the `forecast_to_floor` package with
[mkdocstrings](https://mkdocstrings.github.io) (static analysis: the package is not imported, so
the docs build needs no database and no training libraries). The code is typed (`mypy --strict`)
and the signatures below are the real ones.

| Page | Modules |
| --- | --- |
| [Forecasting](forecast.md) | `forecast.metrics`, `forecast.panel`, `forecast.backtest`, `forecast.features.builder`, `forecast.models`, `forecast.ensemble`, `forecast.uncertainty`, `forecast.final` |
| [Optimization](optim.md) | `optim.params`, `optim.model`, `optim.pipeline`, `optim.whatif` |
| [Agent](agent.md) | `agent.tools`, `agent.sql_guard`, `agent.graph` |
| [Data access & settings](platform.md) | `repository`, `settings` |
| [Glossary](glossary.md) | WMAPE, MAPE, bias, VSS, MILP, origin, tuning and confirm origins, … |

!!! tip "Conventions"
    Docstrings use the Google style. Setups are identified as `round:setup` strings, dates are
    `pandas.Timestamp` in the forecasting code and ISO strings at the API and tool boundary.
