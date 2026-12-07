# Forecast-to-Floor

**From a daily orders forecast to a warehouse staffing plan — with an AI analyst on top.**

Built on the [Rohlik Orders Forecasting Challenge](https://www.kaggle.com/competitions/rohlik-orders-forecasting-challenge)
(7 e-grocery warehouses across Czechia, Germany and Hungary; daily orders from 2020-12 to 2024-03;
a 61-day test period from 2024-03-16 to 2024-05-15).

The project has three parts:

1. **Forecast:** a rolling-origin experiment framework comparing LightGBM and XGBoost (main
   models) with AutoARIMA, Prophet and a Temporal Fusion Transformer. Models are scored on WMAPE
   and bias with breakdowns and tracked in MLflow. The test period is used only for the final
   forecast.
2. **Optimize:** a staff-scheduling MILP (Pyomo + HiGHS) that turns the forecast, and its
   uncertainty, into a roster with overtime and temp-worker decisions.
3. **Explain:** a LangGraph agent and a React dashboard to explore forecasts, model comparisons
   and staffing what-ifs.

> Status: work in progress. Phase 0 (foundations) is underway.

## Quick start

Requires [uv](https://docs.astral.sh/uv/), Docker and Python 3.12.

```bash
make install   # deps + git hooks
make check     # lint, type-check, unit tests
make up        # Postgres on :55433, MLflow UI on http://localhost:5050
make data      # Kaggle API (needs ~/.kaggle/kaggle.json), or: make data DATA_FROM=<dir with CSVs>
make db        # Alembic migrations + load raw/core schemas
make docs      # documentation site at http://localhost:8001
```

## Configuration

Settings come from environment variables with the `F2F_` prefix (see
`src/forecast_to_floor/settings.py`). Put local overrides in a `.env` file, which is gitignored.

| Variable | Default | Purpose |
| --- | --- | --- |
| `F2F_DATABASE_URL` | `postgresql+psycopg://f2f:f2f@localhost:55433/f2f` | Postgres connection |
| `F2F_MLFLOW_TRACKING_URI` | `http://localhost:5050` | MLflow server |
| `F2F_DATA_DIR` | `./data` | Local data folder |

## Licence and data

Code: MIT. The competition data belongs to Rohlik Group and is downloaded through the Kaggle API
under the competition rules. It is not redistributed in this repository.
