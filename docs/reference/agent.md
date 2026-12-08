---
title: "Agent API"
description: "The agent assembly, the typed tools and the SQL guard."
---

# Agent API

## Graph

::: forecast_to_floor.agent.graph
    options:
      members:
        - make_model
        - ScopeGuard
        - build_agent

## Tools

::: forecast_to_floor.agent.tools
    options:
      members:
        - build_tools

## SQL guard

::: forecast_to_floor.agent.sql_guard
    options:
      members:
        - SQLRejectedError
        - validate
        - run_query
        - describe_schema
