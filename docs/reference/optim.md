---
title: "Optimization API"
description: "Operations parameters, the two-stage MILP, studies and what-if analysis."
---

# Optimization API

## Parameters

::: forecast_to_floor.optim.params
    options:
      members:
        - OpsParams
        - load_config
        - roster_patterns
        - generate
        - required_hours

## Model

::: forecast_to_floor.optim.model
    options:
      members:
        - PlanResult
        - solve_plan

## Studies

::: forecast_to_floor.optim.pipeline
    options:
      members:
        - StudyResult
        - run_study
        - vss_table

## What-if

::: forecast_to_floor.optim.whatif
    options:
      members:
        - WhatIfRequest
        - apply_overrides
        - run_what_if
