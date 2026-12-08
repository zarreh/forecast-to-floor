---
title: "Data platform"
description: "Postgres, Alembic migrations, MLflow experiment tracking and Optuna storage."
---

# Data platform

```mermaid
flowchart LR
    subgraph COMPOSE["docker compose (make up)"]
        PG[("Postgres 18<br/>:55433")]
        ML["MLflow server<br/>:5050"]
    end
    PG --- DBF[("f2f<br/>raw · core · forecast · optim · app")]
    PG --- DBM[("mlflow<br/>tracking backend")]
    PG --- DBO[("optuna<br/>studies")]
    ML --> DBM
    CLI[f2f CLI] --> DBF
    CLI --> ML
    CLI --> DBO
```

One Postgres container hosts three databases: `f2f` (application data), `mlflow` (the tracking
backend) and `optuna` (hyper-parameter studies); `docker/postgres/init` creates the last two. The
port is bound to `127.0.0.1` only.

## Migrations

The schema is managed by **Alembic** with four revisions in
`src/forecast_to_floor/db/migrations/versions`:

| Revision | Adds |
| --- | --- |
| `0001_core` | `raw`, `core` and `app` schemas: warehouse, calendar, daily orders, forecast targets |
| `0002_forecast` | `forecast.backtest_run`, `backtest_prediction`, `backtest_metric`, `feature_importance` |
| `0003_optim` | `optim` schema: parameters, plans, roster, daily plan, evaluations |
| `0004_final_forecast` | `forecast.final_run` and `final_forecast` |

```bash
uv run f2f db migrate     # alembic upgrade head: creates schemas and tables
uv run f2f db load        # idempotent: one transaction replaces raw and core content
```

The production container runs `f2f db migrate` on every deploy (`deploy/deploy.sh`). Table and
column comments in the SQLAlchemy models double as the schema documentation the agent reads
through `describe_tables`.

## MLflow

Every backtest setup is logged to MLflow (`--mlflow`, on by default): one experiment per round,
one parent run per setup and split (`<setup> [<split>]`) with the flattened model spec as
parameters and the headline metrics and fit time, and one **nested run per origin** with its own
scores. The MLflow run id is the primary key of `forecast.backtest_run`, which links the SQL
results back to the tracking UI.

```bash
make up                         # MLflow UI on http://localhost:5050
uv run f2f forecast backtest configs/experiments/r1_families.yaml            # logs to MLflow and Postgres
uv run f2f forecast backtest configs/experiments/r1_families.yaml --no-mlflow  # Postgres only
```

MLflow is a development tool: the production deployment does not run it, and the dashboard never
depends on it. Everything the app shows lives in Postgres.

## Optuna

`f2f forecast tune` runs an Optuna study (TPE sampler, median pruner) on the **tuning origins
only**. Trials report the running mean WMAPE origin by origin, so clearly worse trials are pruned
early. Studies are stored in the `optuna` database and resume by name (`--study`). The best trial
is written to `configs/experiments/r3_tuned_<engine>.yaml`, which is then re-run through the normal
pipeline on tuning *and* confirm origins.

## Why Postgres for everything

- One system to run, back up and seed; the production stack is two containers.
- Results are relational (runs × origins × warehouses × dates), which is what SQL is good at.
- The same tables serve the API, the agent's guarded SQL, the dashboard and the documentation
  figures, so there is no export step to go stale.
- Agent threads live in the same database (`app` schema), with no extra store to operate.
