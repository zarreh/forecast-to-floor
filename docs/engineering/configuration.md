---
title: "Configuration"
description: "Every F2F_* environment variable and the YAML configuration files."
---

# Configuration

Settings are environment variables with the `F2F_` prefix, read by
`forecast_to_floor.settings.Settings` (pydantic-settings, [API](../reference/platform.md#settings)).
Put local overrides in a `.env` file, which is gitignored; production values go in
`deploy/prod.env`. **Never commit secrets.**

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `F2F_DATABASE_URL` | `postgresql+psycopg://f2f:f2f@localhost:55433/f2f` | Postgres connection |
| `F2F_MLFLOW_TRACKING_URI` | `http://localhost:5050` | MLflow server |
| `F2F_OPTUNA_STORAGE_URL` | `postgresql+psycopg://f2f:f2f@localhost:55433/optuna` | Optuna study storage |
| `F2F_DATA_DIR` | `./data` | Local data folder (`raw/` holds the CSVs) |
| `F2F_KAGGLE_COMPETITION` | `rohlik-orders-forecasting-challenge` | Competition slug for `f2f data fetch` |
| `F2F_LLM_PROVIDER` | `openai` | Any `init_chat_model` provider (`openai`, `ollama`, `anthropic`, …) |
| `F2F_LLM_MODEL` | `gpt-4.1-mini` | Agent model name |
| `F2F_OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama endpoint |
| `F2F_OLLAMA_NUM_CTX` | `16384` | Ollama context window (its default is too small for tool calls) |
| `F2F_AGENT_MAX_MODEL_CALLS` | `10` | Model calls per agent run |
| `F2F_AGENT_MAX_TOOL_CALLS` | `12` | Tool calls per agent run |
| `F2F_AGENT_MAX_QUESTION_CHARS` | `1000` | Longest accepted question |
| `F2F_THREAD_RETENTION_DAYS` | `1` | Conversations idle this long are deleted (hourly; `0` keeps them). The session cookie lives as long |
| `F2F_COOKIE_SECURE` | `false` | Send the session cookie over HTTPS only (`true` in production) |
| `F2F_TRUST_PROXY_HEADERS` | `false` | Use `X-Forwarded-For` for rate limits (behind nginx) |
| `F2F_AGENT_RATE_PER_MINUTE` | `6` | Agent runs per IP per minute |
| `F2F_AGENT_RATE_PER_DAY` | `60` | Agent runs per IP per day |
| `F2F_AGENT_DAILY_BUDGET` | `800` | Global cap on agent runs per day |
| `F2F_WHATIF_RATE_PER_MINUTE` | `20` | What-if runs per IP per minute |
| `F2F_WHATIF_RATE_PER_DAY` | `300` | What-if runs per IP per day |

Other variables used outside the `F2F_` namespace: `OPENAI_API_KEY` (agent model, never stored in
the repository), `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` (Docker Compose) and the
LangSmith ones below.

### LangSmith tracing { #langsmith }

Tracing is off until both of these are set; LangChain reads them itself, so nothing else changes.

| Variable | Value |
| --- | --- |
| `LANGSMITH_TRACING` | `true` to send runs to LangSmith |
| `LANGSMITH_API_KEY` | A LangSmith API key |
| `LANGSMITH_PROJECT` | Project name (`forecast-to-floor` in the production compose file; `default` otherwise) |
| `LANGSMITH_ENDPOINT` | Optional, e.g. `https://eu.api.smith.langchain.com` for the EU region |

Each run is named `floor_analyst` and tagged `floor-analyst` and `model:<provider>/<model>`
(`make eval` adds `eval` and `case:<id>`). Its metadata holds `thread_id`, a hash of the browser's
session and the page the question was asked from, so the LangSmith *Threads* view groups a
conversation's turns. The raw session cookie is never sent. The server logs at startup whether
tracing is on, and `/api/health` reports it, which switches on the chat's "logged for debugging"
note.

!!! example "Switching the agent to a local model"
    ```bash
    make serve LLM_PROVIDER=ollama LLM_MODEL=qwen3:8b
    # or: F2F_LLM_PROVIDER=ollama F2F_LLM_MODEL=qwen3:8b uv run uvicorn forecast_to_floor.api.server:app
    ```
    `make serve` uses OpenAI when `OPENAI_API_KEY` is set and Ollama otherwise.

## YAML configuration

| File | Content |
| --- | --- |
| `configs/backtest.yaml` | Horizon (61 days), minimum history (90 days), tuning and confirm origins |
| `configs/experiments/r1_families.yaml` | Round 1: five families with default settings |
| `configs/experiments/r2_ablations.yaml`, `r2b_combinations.yaml` | Round 2 ablations and combinations |
| `configs/experiments/r3_tuned_lightgbm.yaml`, `r3_tuned_xgboost.yaml` | Best Optuna trials (written by `f2f forecast tune`) |
| `configs/optim.yaml` | Synthetic labour assumptions: minutes per order, wages, premiums, shifts, capacities, temp pools |
| `configs/data_manifest.yaml` | SHA-256 checksums of the competition files |

An experiment file is a list of setups, each a model `type`, `params` and `features`; setups can
inherit from a `base` block (see `r2b_combinations.yaml`).
