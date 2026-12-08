---
title: "Database"
description: "Five Postgres schemas, an entity-relationship diagram and what each table holds."
---

# Database

Postgres 18 runs in Docker (`make up`). Alembic manages the schema
(`src/forecast_to_floor/db/migrations`, four revisions) and `make db` loads the data. Everything
downstream (API, agent, dashboard, figures) reads from here, which is what makes every number in
this site traceable.

| Schema | Purpose | Tables |
| --- | --- | ---: |
| `raw` | Competition CSVs exactly as downloaded, replaced on every load | 5 |
| `core` | Typed, curated tables everything downstream reads | 4 |
| `forecast` | Backtest runs, metrics, predictions, feature importance and the final forecast | 6 |
| `optim` | Synthetic operations parameters, staffing plans, rosters and KPIs | 6 |
| `app` | Alembic version table, agent threads and app state | 5 |

## Entity-relationship diagrams

Primary keys are marked `PK`. Relationships are by key, enforced by foreign keys inside `core` and
by convention (`run_id`, `plan_id`) in `forecast` and `optim`.

### `core`

```mermaid
erDiagram
    core_warehouse ||--o{ core_calendar : "has"
    core_warehouse ||--o{ core_daily_orders : "has"
    core_warehouse ||--o{ core_forecast_target : "has"
    core_warehouse {
        text warehouse PK
        text country
        date first_date
        date last_date
        int n_days
    }
    core_calendar {
        text warehouse PK
        date date PK
        text period "train or future"
        bool holiday
        bool shops_closed
        bool school_holidays
    }
    core_daily_orders {
        text warehouse PK
        date date PK
        float orders
        float user_activity_2
    }
    core_forecast_target {
        text id PK "Kaggle row id"
        text warehouse
        date date
    }
```

### `forecast`

```mermaid
erDiagram
    forecast_backtest_run ||--o{ forecast_backtest_prediction : "stores"
    forecast_backtest_run ||--o{ forecast_backtest_metric : "scores"
    forecast_backtest_run ||--o{ forecast_feature_importance : "explains"
    forecast_final_run ||--o{ forecast_final_forecast : "produces"
    forecast_final_run ||--o| forecast_final_explain_run : "explained by"
    forecast_final_explain_run ||--o{ forecast_final_explanation : "per day"
    forecast_final_explain_run ||--o{ forecast_final_contribution : "per feature"
    forecast_backtest_run {
        text run_id PK "MLflow run"
        text round
        text setup
        text split "tuning or confirm"
        float wmape_mean
        jsonb spec
    }
    forecast_backtest_prediction {
        text run_id PK
        date origin PK
        text warehouse PK
        date date PK
        float y
        float yhat
    }
    forecast_backtest_metric {
        text run_id PK
        text breakdown PK
        text key PK
        float wmape
        float bias
    }
    forecast_feature_importance {
        text run_id PK
        text feature PK
        float importance
    }
    forecast_final_run {
        text run_name PK
        text setup
        date cutoff
        float kaggle_private_mape
    }
    forecast_final_forecast {
        text run_name PK
        text warehouse PK
        date date PK
        float yhat
        float p10
        float p90
    }
    forecast_final_explain_run {
        text run_name PK
        jsonb tree_members
        float tree_share
        text blend_label "TFT"
    }
    forecast_final_explanation {
        text run_name PK
        text warehouse PK
        date date PK
        float level
        float baseline
        float blend
        float yhat
    }
    forecast_final_contribution {
        text run_name PK
        text warehouse PK
        date date PK
        text feature PK
        text family
        text value
        float contribution "orders"
    }
```

### `optim`

```mermaid
erDiagram
    optim_plan ||--o{ optim_plan_roster : "rosters"
    optim_plan ||--o{ optim_plan_daily : "recourse"
    optim_plan ||--o{ optim_plan_evaluation : "priced by"
    optim_warehouse_params {
        text warehouse PK
        float minutes_per_order
        float hourly_wage
        int max_headcount
    }
    optim_plan {
        text plan_id PK
        text study
        text kind "deterministic or stochastic"
        int headcount
        float expected_cost
    }
    optim_plan_roster {
        text plan_id PK
        text warehouse PK
        text pattern PK
        text shift PK
        int workers
    }
    optim_plan_daily {
        text plan_id PK
        text warehouse PK
        date date PK
        text shift PK
        float required
        float overtime
    }
    optim_plan_evaluation {
        text plan_id PK
        text demand_set PK
        text warehouse PK
        float total_cost
        float service_level
    }
```

## `core` tables

| Table | Grain | Rows | Notes |
| --- | --- | ---: | --- |
| `core.warehouse` | warehouse | 7 | City, country, history span |
| `core.calendar` | warehouse × date | 15,176 | 2019-01-01 to 2024-12-07; `period` is `train` or `future` |
| `core.daily_orders` | warehouse × date | 7,340 | Orders and the two user-activity signals (train only) |
| `core.forecast_target` | Kaggle id | 397 | The test rows to forecast |

The load is idempotent: one transaction replaces `raw` and `core` content.

## `forecast` and `optim` tables

| Table | Grain | Rows | Written by |
| --- | --- | ---: | --- |
| `forecast.backtest_run` | setup × split | 55 | `f2f forecast backtest`, `ensemble` |
| `forecast.backtest_prediction` | run × origin × warehouse × date | 123,942 | same |
| `forecast.backtest_metric` | run × breakdown × key | 2,339 | same |
| `forecast.feature_importance` | run × feature | 1,641 | tree-model runs |
| `forecast.final_run`, `final_forecast` | run / warehouse × date | 2 / 794 | `f2f forecast final` |
| `forecast.final_explain_run`, `final_explanation` | run / warehouse × date | 1 / 397 | `f2f forecast final`, `explain` |
| `forecast.final_contribution` | run × warehouse × date × feature | 17,865 | same |
| `optim.warehouse_params`, `param_set` | warehouse / set | 7 / 1 | `f2f optim params` |
| `optim.plan` | study × kind | 8 | `f2f optim study` |
| `optim.plan_roster` | plan × warehouse × pattern × shift | 1,078 | same |
| `optim.plan_daily` | plan × warehouse × date × shift | 10,242 | same |
| `optim.plan_evaluation` | plan × demand set × warehouse | 112 | same |

Setups are identified as `round:setup` (for example `r5_ensembles:r5_gbm_tft_both`), so names
are unique across experiment rounds. The agent's read-only SQL tool sees `core`, `forecast` and
`optim`, never `raw` or `app` ([Tools & guardrails](../agent/tools.md)).
