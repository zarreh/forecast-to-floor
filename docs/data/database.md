# Database

Postgres 18 runs in Docker (`make up`). The schema is managed by Alembic
(`src/forecast_to_floor/db/migrations`) and the data is loaded by `make db`.

| Schema | Purpose |
| --- | --- |
| `raw` | Competition CSVs exactly as downloaded, replaced on every load |
| `core` | Typed, curated tables everything downstream reads |
| `forecast` | Backtest metrics, predictions and the final forecast (Phase A) |
| `optim` | Synthetic operations parameters, staffing plans and KPIs (Phase B) |
| `app` | Alembic version table, agent threads and app state |

## `core` tables

| Table | Grain | Notes |
| --- | --- | --- |
| `core.warehouse` | warehouse | City, country, history span |
| `core.calendar` | warehouse × date | 2019-01-01 to 2024-12-07; `period` is `train` or `future` |
| `core.daily_orders` | warehouse × date | Orders and user-activity signals (train only) |
| `core.forecast_target` | Kaggle id | The 397 test rows to forecast |

The load is idempotent: it runs in one transaction and replaces `raw` and `core` content.
