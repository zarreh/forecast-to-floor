---
title: "Data access & settings API"
description: "The shared read-side repository and the runtime settings."
---

# Data access & settings API

## Repository

The queries below are shared by the dashboard API and the agent tools: they only read.

::: forecast_to_floor.repository
    options:
      members:
        - split_label
        - UnknownSetupError
        - resolve_setups
        - warehouses
        - actuals
        - holidays
        - final_run
        - final_forecast
        - leaderboard
        - model_breakdown
        - backtest_series
        - origins
        - feature_importance
        - plans
        - plan_evaluations
        - plan_roster
        - plan_daily

## Settings { #settings }

::: forecast_to_floor.settings
    options:
      members:
        - Settings
        - get_settings
