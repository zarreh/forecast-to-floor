---
title: "Command line"
description: "The f2f command groups with their real --help output, and the make targets that wrap them."
---

# Command line

`f2f` is a [Typer](https://typer.tiangolo.com) app (`forecast_to_floor.cli:app`), installed as a
console script. The help text below is captured from the code by `scripts/cli_help.py`
(`make cli-docs`), so it cannot drift from the commands.

```mermaid
flowchart LR
    F2F[f2f] --> V[version]
    F2F --> D[data]
    F2F --> DB[db]
    F2F --> FC[forecast]
    F2F --> OP[optim]
    D --> D1[fetch]
    DB --> DB1[migrate]
    DB --> DB2[load]
    FC --> F1[backtest]
    FC --> F2[tune]
    FC --> F3[ensemble]
    FC --> F4[final]
    FC --> F5[submit]
    FC --> F6[leaderboard]
    OP --> O1[params]
    OP --> O2[study]
```

=== "f2f"

    ```text
    --8<-- "docs/.snippets/cli/f2f.txt"
    ```

=== "f2f data"

    ```text
    --8<-- "docs/.snippets/cli/f2f-data.txt"
    ```

    ```text
    --8<-- "docs/.snippets/cli/f2f-data-fetch.txt"
    ```

=== "f2f db"

    ```text
    --8<-- "docs/.snippets/cli/f2f-db.txt"
    ```

=== "f2f forecast"

    ```text
    --8<-- "docs/.snippets/cli/f2f-forecast.txt"
    ```

=== "f2f optim"

    ```text
    --8<-- "docs/.snippets/cli/f2f-optim.txt"
    ```

## Forecast commands

??? abstract "`f2f forecast backtest`"

    ```text
    --8<-- "docs/.snippets/cli/f2f-forecast-backtest.txt"
    ```

??? abstract "`f2f forecast tune`"

    ```text
    --8<-- "docs/.snippets/cli/f2f-forecast-tune.txt"
    ```

??? abstract "`f2f forecast ensemble`"

    ```text
    --8<-- "docs/.snippets/cli/f2f-forecast-ensemble.txt"
    ```

??? abstract "`f2f forecast final`"

    ```text
    --8<-- "docs/.snippets/cli/f2f-forecast-final.txt"
    ```

??? abstract "`f2f forecast submit`"

    ```text
    --8<-- "docs/.snippets/cli/f2f-forecast-submit.txt"
    ```

??? abstract "`f2f forecast leaderboard`"

    ```text
    --8<-- "docs/.snippets/cli/f2f-forecast-leaderboard.txt"
    ```

## Optimisation commands

??? abstract "`f2f optim params`"

    ```text
    --8<-- "docs/.snippets/cli/f2f-optim-params.txt"
    ```

??? abstract "`f2f optim study`"

    ```text
    --8<-- "docs/.snippets/cli/f2f-optim-study.txt"
    ```

## CLI or make?

=== "make"

    ```bash
    make up          # Postgres + MLflow
    make data        # f2f data fetch
    make db          # f2f db migrate && f2f db load
    make serve       # API + agent + dashboard
    ```

=== "f2f"

    ```bash
    uv run f2f forecast backtest configs/experiments/r1_families.yaml
    uv run f2f forecast tune lightgbm --trials 50
    uv run f2f forecast ensemble ens_gbm_tft_mean --method mean \
        --member r3_tuned_lightgbm:lightgbm_tuned \
        --member r3_tuned_xgboost:xgboost_tuned \
        --member r1_families:tft
    uv run f2f forecast final r4_ensembles:ens_gbm_tft_mean
    uv run f2f optim params && uv run f2f optim study --name test_period
    ```

`make` wraps the environment and service steps; the science steps are `f2f` commands so each one
is a documented, repeatable unit ([Reproduce](../reproduce.md)).
