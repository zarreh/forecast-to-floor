# AGENTS.md — conventions for humans and coding agents

## Toolchain
- Python 3.12, managed with **uv** (`uv add`, `uv run`). Never use pip directly.
- Lint and format with **ruff**; type-check with **mypy --strict** on `src/`; test with **pytest**.
- Gate: `make check` must pass before every commit.

## Layout
- `src/forecast_to_floor/` is the package. One subpackage per concern: `data`, `db`,
  `forecast`, `optim`, `agent`, `api`.
- `configs/` holds YAML experiment and solver configs; there are no magic numbers in code.
- `tests/` holds unit tests. Tests that need Postgres are marked `@pytest.mark.db`.
- `notebooks/` is for exploration only. Anything reused moves into the package.
- `docs/` is the MkDocs site. Update it in the same commit as the behaviour change.

## Forecasting rules (non-negotiable)
- **The test period is never used for tuning or model selection.** Selection happens on
  rolling-origin backtests over the training period. The test period is used only for the
  final forecast and the Kaggle late-submission score.
- **No leakage.** Columns that exist only in train (`user_activity_*`, weather, shutdown flags…)
  may be used only as values known at the forecast origin, never as future covariates.
- Metrics are WMAPE and bias (plus MAPE for Kaggle parity), reported overall and by breakdown.

## Git
- Commit every small, working step with a clear imperative message. Push at the end of each phase.
