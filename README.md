# Forecast-to-Floor

**From a daily orders forecast to a warehouse staffing plan — with an AI analyst on top.**

Built on the [Rohlik Orders Forecasting Challenge](https://www.kaggle.com/competitions/rohlik-orders-forecasting-challenge)
(7 e-grocery warehouses across Czechia, Germany and Hungary; daily orders from 2020-12 to 2024-03;
a 61-day test period from 2024-03-16 to 2024-05-15).

The project has three parts:

1. **Forecast:** a rolling-origin experiment framework comparing LightGBM and XGBoost (main
   models) with AutoARIMA, Prophet and a Temporal Fusion Transformer. Models are scored on WMAPE
   and bias with breakdowns and tracked in MLflow. The test period is used only for the final
   forecast, and every forecast day is explained with exact TreeSHAP, in orders.
2. **Optimize:** a staff-scheduling MILP (Pyomo + HiGHS) that turns the forecast, and its
   uncertainty, into a roster with overtime and temp-worker decisions.
3. **Explain:** a LangGraph agent and a React dashboard to explore forecasts, model comparisons
   and staffing what-ifs. The agent has its own page with a gallery of tested prompts (most of
   them answer things no dashboard page shows), draws every result as the chart that fits, sees
   the page you are on, and works on phones.

## Results at a glance

| | |
| --- | --- |
| **Final model** | Ensemble giving a third each to tuned LightGBM, tuned XGBoost (both with a trend feature, two seeds each) and a Temporal Fusion Transformer (two variants) |
| **Backtest WMAPE** | 4.90% on 7 tuning origins · **4.64% ± 0.57 on 3 held-back confirm origins** (bias −0.3%) |
| **Beat** | Default LightGBM 4.73% ± 1.08 · TFT 6.07% · AutoARIMA 5.97% · Prophet 7.00% (confirm) |
| **Staffing** | Two-stage stochastic MILP: 0.2–0.4% cheaper out of sample than planning on the point forecast; the gain is largest when overtime and temps are scarce |
| **AI analyst** | 13 typed tools, SHAP explanations of every forecast day, charts picked from each result's shape, scope guard, call limits, guarded read-only SQL, per-browser threads deleted after a day, optional LangSmith tracing, AG-UI streaming |

Full documentation: <https://docs-f2f.zarreh.ai/> (source in `docs/`; `make docs` serves it locally at
http://localhost:8001). It covers the methodology, every experiment round, the staffing model, the
agent, the dashboard, the CLI and the deployment, with figures generated from the database.

## Quick start

Requires [uv](https://docs.astral.sh/uv/), Docker and Python 3.12.

```bash
make install   # deps + git hooks
make check     # lint, type-check, unit tests
make up        # Postgres on :55433, MLflow UI on http://localhost:5050
make seed      # restore all results from the committed seed (data/seed): dashboard and agent work at once
make data db   # or rebuild core from the committed raw CSVs (data/raw), then re-run the experiments
make docs      # documentation site at http://localhost:8001 (self-contained: no CDN needed)
make figures   # regenerate the documentation figures from the database (light + dark PNGs)
```

Reproduce the forecasting and staffing results:

```bash
uv run f2f forecast backtest configs/experiments/r1_families.yaml        # and r2*, r3* rounds
uv run f2f forecast tune lightgbm --trials 50                             # Optuna, tuning origins
uv run f2f forecast backtest configs/experiments/r5_young_ablation.yaml  # and the other r5_* rounds
uv run f2f forecast ensemble r5_gbm_tft_both --method family_mean --round r5_ensembles \
    --member r5_young_ablation:lgbm_trend_only_s42 --member r5_young_ablation:lgbm_trend_only_s1 \
    --member r5_young:xgb_young_feats_s42 --member r5_young:xgb_young_feats_s1 \
    --member r5_tft:tft_ahead --member r1_families:tft
uv run f2f forecast final r5_ensembles:r5_gbm_tft_both --run-name final_v2  # test-period forecast + SHAP
uv run f2f optim params && uv run f2f optim study --name test_period     # staffing plans
```

Run the app (API + agent + dashboard):

```bash
make serve        # services + dashboard build + API/agent at http://localhost:8090
# Uses OpenAI if OPENAI_API_KEY is set, otherwise local Ollama (qwen3:8b).
# Options: make serve PORT=8095 LLM_PROVIDER=ollama LLM_MODEL=qwen3:8b
```

## Configuration

Settings come from environment variables with the `F2F_` prefix (see
`src/forecast_to_floor/settings.py`). Put local overrides in a `.env` file, which is gitignored.

| Variable | Default | Purpose |
| --- | --- | --- |
| `F2F_DATABASE_URL` | `postgresql+psycopg://f2f:f2f@localhost:55433/f2f` | Postgres connection |
| `F2F_MLFLOW_TRACKING_URI` | `http://localhost:5050` | MLflow server |
| `F2F_DATA_DIR` | `./data` | Local data folder |
| `F2F_LLM_PROVIDER` / `F2F_LLM_MODEL` | `openai` / `gpt-4.1-mini` | Agent model (any `init_chat_model` provider, e.g. `ollama` / `qwen3:8b`) |
| `F2F_TRUST_PROXY_HEADERS` | `false` | Use `X-Forwarded-For` for rate limits (behind nginx) |

## Licence and data

Code: MIT. The competition data belongs to Rohlik Group and Kaggle. The original files (1.4 MB)
and a database seed derived from them are included in `data/` so the project runs from a fresh
clone; they stay under the competition's terms, not the MIT licence. See [data/README.md](data/README.md).
