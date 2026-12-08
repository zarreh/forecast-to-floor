---
title: "Tools & guardrails"
description: "The 12 typed tools of the Floor Analyst and the controls that keep a public endpoint safe and honest."
---

# Tools & guardrails

## Tools { #tools }

All tools are read-only and return compact JSON (at most 120 rows to the model).

| Tool | What it does |
| --- | --- |
| `list_warehouses` | Warehouses with country, history and average daily orders over the last 90 days |
| `get_actual_orders` | History for one warehouse and date range (kept to ≤ 120 days), with holiday names |
| `get_forecast` | Test-period forecast with its 80% band and precomputed period totals, plus the Kaggle score fields; without a warehouse (or `ALL`), totals per warehouse |
| `get_model_leaderboard` | Backtest ranking on tuning or confirm origins; by default the best setup of each model family |
| `compare_models` | WMAPE and bias of 1–6 setups by warehouse, horizon week, weekday, day type, origin or month |
| `get_backtest_series` | Forecast vs actual for one backtest window and warehouse, for up to 4 setups |
| `get_feature_importance` | Gain importance of a tree model |
| `get_staffing_plan` | Deterministic vs stochastic plans: headcount, cost breakdown, service level, and a precomputed `comparison` naming the cheaper plan per demand set |
| `get_roster` | Permanent workers per weekly pattern and shift for one plan and warehouse, with each pattern's days off spelled out and totals per shift |
| `run_staffing_what_if` | Bounded re-planning ([bounds](../optim/what-if.md#bounds)) |
| `describe_tables` | Tables and columns available to `run_sql` |
| `run_sql` | One guarded, read-only `SELECT` for what no other tool answers (weekday patterns, yearly totals, weather and shutdown effects, run times, staffing assumptions) |

## Guardrails { #guardrails }

| Risk | Control |
| --- | --- |
| Off-topic use of a public endpoint | **Scope guard** middleware: a short classifier call before the agent runs; off-topic questions get a fixed reply and use no tools (the verdict is never streamed). If the classifier errors, it fails open and the agent's own scope rules apply |
| Runaway loops and cost | `ModelCallLimitMiddleware` (10 calls per run), `ToolCallLimitMiddleware` (12), per-IP rate limits (6 per minute, 60 per day) and a global daily budget (800 runs) |
| SQL misuse | `run_sql` accepts only one `SELECT` over `core`, `forecast` and `optim` (parsed with sqlglot), blocks `pg_*` and other server functions, `SELECT INTO` and locks, caps `LIMIT` at 200, and runs in a read-only transaction with a 5-second timeout |
| Prompt injection via the client | The server uses only the newest user message (text only, ≤ 1,000 characters); history, state and tools come from the server-side thread, never from the client. The dashboard's page context is cut to one line of ≤ 600 characters, labelled as data in the prompt and kept out of the stored thread |
| Made-up numbers | The system prompt requires every figure to come from a tool in the conversation, and the UI shows the tool results next to the answer |
| Tool failures | A failing tool becomes an error message the model can react to, not a crashed run |
| Concurrent writes to a thread | One running answer per thread; a second request gets HTTP 409 |

### What the SQL guard rejects

```python
run_sql("delete from core.daily_orders")
# {'kind': 'error', 'message': 'Query rejected: Only SELECT queries are allowed'}
```

The guard parses the statement instead of pattern-matching it: it requires exactly one statement,
checks that every table lives in an allowed schema (CTE names are allowed), rejects any
`INSERT`, `UPDATE`, `DELETE`, `DROP`, `CREATE` or command node anywhere in the tree, and caps
`LIMIT`. Execution then adds a second layer: a read-only transaction and a timeout. Unit tests
(`tests/test_sql_guard.py`) cover the rejections.

!!! note "What the limits do not do"
    Per-IP limits are in memory and per process, and the daily budget protects the OpenAI bill,
    not the database. For a public demo that is the right trade-off; a multi-instance deployment
    would need shared state (Redis) for the limiter.
