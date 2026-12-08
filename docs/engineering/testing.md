---
title: "Testing"
description: "Test layers, markers, what is asserted and what is not."
---

# Testing

`make check` (ruff, mypy `--strict`, unit tests) runs in about ten seconds and gates every commit;
CI runs the same plus the strict docs build and the frontend checks.

| Layer | Command | Needs | Count |
| --- | --- | --- | --- |
| Unit tests | `make test` (`pytest -m "not db and not slow"`) | nothing | 70 tests |
| Database tests | `make test-db` (`pytest -m db`) | `make up`, data loaded | marked `@pytest.mark.db` |
| Slow model smoke tests | `make test-slow` (`pytest -m slow`) | train and dl groups | ARIMA, Prophet, TFT |
| Agent evaluation | `make eval` (`pytest evals -m eval`) | Postgres and an LLM | 8 question-bank cases |
| Frontend | `make ui-check` | `make ui-install` | type-check, ESLint, Vitest |

Markers are registered in `pyproject.toml` and `--strict-markers` is on, so a typo in a marker
fails the run instead of silently skipping tests.

## What the tests assert

=== "Leakage and backtesting"

    - the context handed to a model **hides the future**: history ends at the cutoff and
      train-only calendar columns are `NULL` after it (`test_backtest.py`);
    - a spy model records every context during a backtest and the test asserts that nothing after
      an origin was visible;
    - targets respect the 61-day window and the 90-day minimum history, and incomplete or
      non-finite predictions are rejected;
    - a training row built at a sub-origin equals a prediction with that cutoff
      (`test_features.py`), and the target transforms round-trip.

=== "Metrics, ensembles, uncertainty"

    - WMAPE, bias and MAPE on hand-computed values; day-type precedence; `summarize` weights
      origins equally;
    - optimised ensemble weights prefer the better member, mean and inverse-WMAPE weights are
      correct, and leave-one-origin-out **never uses the held-out origin**;
    - the error model recovers known noise scales on synthetic residuals, scenarios are
      correlated within a path and centred, and interval coverage is computed correctly.

=== "Data and experiments"

    - fetching copies and **verifies checksums**, and rejects a modified file or missing
      credentials; the calendar leaves train-only columns `NULL` in the future and rejects
      overlapping periods;
    - experiment files merge `base` blocks, reject duplicate setup names, and **every committed
      experiment file parses**; `f2f forecast tune` writes a runnable experiment;
    - the GBMs learn a synthetic pattern, level weighting and importance behave, and the
      per-series models return valid forecasts (slow tests).

=== "Optimisation"

    - every roster pattern works exactly five days; required hours split by the shift shares;
    - a plan covers demand and recourse order is overtime, then temps, then unmet;
    - the shared Prague temp pool is respected; a stochastic plan uses all scenarios;
    - a study prices both plans out of sample, and the what-if is bounded and reports deltas.

=== "Agent and API"

    - the scope guard blocks off-topic questions and lets project questions through;
    - tools return JSON payloads, setup names resolve to `round:setup` labels, and an unknown
      warehouse returns an error payload instead of crashing;
    - the SQL guard accepts a `SELECT` and rejects other statements, other schemas, server
      functions, `SELECT INTO` and oversized limits;
    - the rate limiter enforces the per-minute, per-day and global limits; data endpoints and the
      holidays endpoint return the expected shapes.

## What is *not* tested

- Statistical quality is not unit-tested: it is established by the backtests themselves
  ([Experiments](../forecast/experiments.md)).
- The live agent is evaluated, not unit-tested: it depends on an LLM
  ([Evaluation & examples](../agent/examples.md)).
- The Docker image is built in CI but not started; the health check is the production smoke test.
