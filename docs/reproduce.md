---
title: "How to reproduce"
description: "From a clean clone to the figures in these docs, with the real commands and time estimates."
---

# How to reproduce

Everything here is reproducible from a clean clone. The Kaggle data is not redistributed: you need
a Kaggle account that has accepted the competition rules.

!!! info "Prerequisites"
    [uv](https://docs.astral.sh/uv/), Docker with the compose plugin, Python 3.12 (uv installs
    it), and for the dashboard Node 22. The TFT is much faster on a GPU; without one, skip it or
    expect hours (see the time table).

## 1. Set up

```bash
git clone https://github.com/zarreh/forecast-to-floor && cd forecast-to-floor
make install   # uv sync (all groups) + pre-commit hooks
make check     # ruff, mypy --strict, unit tests (about 10 s)
```

## 2. Services and data

```bash
make up        # Postgres on :55433 and the MLflow UI on http://localhost:5050
make data      # Kaggle API (needs ~/.kaggle/kaggle.json), or: make data DATA_FROM=<folder with the CSVs>
make db        # Alembic migrations, then load raw and core (idempotent)
make test-db   # optional: integration tests against the running Postgres
```

Every file is verified against the checksums in `configs/data_manifest.yaml`.

## 3. Forecasting

```bash
uv run f2f forecast backtest configs/experiments/r1_families.yaml        # Round 1: five families
uv run f2f forecast backtest configs/experiments/r2_ablations.yaml       # Round 2 (and r2b_combinations.yaml)
uv run f2f forecast tune lightgbm --trials 50                            # Round 3, Optuna on tuning origins
uv run f2f forecast tune xgboost --trials 50
uv run f2f forecast backtest configs/experiments/r3_tuned_lightgbm.yaml --split all
uv run f2f forecast backtest configs/experiments/r3_tuned_xgboost.yaml --split all
uv run f2f forecast ensemble ens_gbm_tft_mean --method mean \
    --member r3_tuned_lightgbm:lightgbm_tuned \
    --member r3_tuned_xgboost:xgboost_tuned \
    --member r1_families:tft                                             # Round 4
uv run f2f forecast leaderboard --split confirm                          # inspect
uv run f2f forecast final r4_ensembles:ens_gbm_tft_mean                  # refit + test-period forecast
uv run f2f forecast submit                                               # optional: Kaggle late submission
```

!!! note "Confirm origins"
    Round 1 and Round 2 run on the tuning origins; scoring the confirm origins for a setup
    (`--split all` or `--split confirm`) is deliberately a separate, later step, after the choice
    is fixed.

## 4. Staffing

```bash
uv run f2f optim params                                        # synthetic parameters from configs/optim.yaml
uv run f2f optim study --name test_period                      # deterministic vs stochastic, test period
uv run f2f optim study --name bt_2023-03-15 --origin 2023-03-15
uv run f2f optim study --name bt_2023-11-15 --origin 2023-11-15
uv run f2f optim study --name bt_2024-01-14 --origin 2024-01-14
uv run python scripts/vss_sensitivity.py                       # flexibility sensitivity (prints a table)
```

## 5. App and documentation

```bash
make serve          # services + dashboard build + API and agent at http://localhost:8090
make eval           # live agent evaluation (needs the LLM configured)
make figures        # regenerate every documentation figure from the database
make docs           # live docs at http://localhost:8001
make docs-build     # strict build into site/
```

`make serve` uses OpenAI if `OPENAI_API_KEY` is set and local Ollama (`qwen3:8b`) otherwise;
override with `make serve LLM_PROVIDER=ollama LLM_MODEL=qwen3:8b`.

## Time estimates

Laptop with an 8 GB GPU and a multi-core CPU. Backtest and plan-solve times are the stored
durations in `forecast.backtest_run` and `optim.plan`; the other rows are estimates.

| Step | Time |
| --- | --- |
| `make check` | about 10 s |
| LightGBM / XGBoost, 7 origins | 23 s / 32 s |
| Prophet, 7 origins | 4 s |
| AutoARIMA, 7 origins | about 2 min (110 s) |
| **TFT, per origin** | **about 4 minutes** (28 min for 7 tuning origins, 12 min for 3 confirm) |
| Optuna, 32–40 trials per engine | tens of minutes (a trial is one backtest, 20–100 s; pruning stops weak trials early) |
| Staffing: deterministic / stochastic plan | 0.5 s / 13–21 s |
| Staffing: one study (both plans + out-of-sample evaluation) | a few minutes |
| `make figures` | 1–2 minutes |
| Final forecast (refit of three members) | about 5 minutes, dominated by the TFT fit |

## What you should see

After the steps above, `uv run f2f forecast leaderboard --split confirm` ranks the ensemble at
the top on confirm WMAPE (4.71% for `ens_gbm_tft_mean` in the stored run), `forecast.final_forecast` has 397
rows, and `optim.plan` has eight plans (four studies × two kinds). Exact numbers can differ in the
last decimals across hardware and library versions; the ranking and the lessons should not.
