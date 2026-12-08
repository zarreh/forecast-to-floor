---
title: "Forecasting API"
description: "Metrics, panel and context, backtest runner, feature builder, models, ensembles, uncertainty, explanations and the final forecast."
---

# Forecasting API

## Metrics

::: forecast_to_floor.forecast.metrics
    options:
      members:
        - wmape
        - bias
        - mape
        - score
        - add_breakdown_columns
        - breakdown
        - summarize

## Panel and context

::: forecast_to_floor.forecast.panel
    options:
      members:
        - Panel
        - ForecastContext

## Backtest

::: forecast_to_floor.forecast.backtest
    options:
      members:
        - Forecaster
        - BacktestConfig
        - build_targets
        - run_origin
        - run_backtest
        - forecast_future
        - fit_future

## Feature builder

::: forecast_to_floor.forecast.features.builder
    options:
      members:
        - FeatureConfig
        - FeatureFrame
        - FeatureBuilder

## Models

::: forecast_to_floor.forecast.models
    options:
      members:
        - ModelSpec
        - build_factory

::: forecast_to_floor.forecast.models.gbm
    options:
      members:
        - GBMForecaster

## Ensemble

::: forecast_to_floor.forecast.ensemble
    options:
      members:
        - load_members
        - fit_weights
        - combine
        - leave_one_origin_out

## Uncertainty

::: forecast_to_floor.forecast.uncertainty

## Explanations

::: forecast_to_floor.forecast.explain
    options:
      members:
        - feature_family
        - log_mean
        - to_orders
        - MemberExplanation
        - explain_member
        - Explanation
        - combine

## Final forecast

::: forecast_to_floor.forecast.final
    options:
      members:
        - backtest_predictions
        - make_final_forecast
