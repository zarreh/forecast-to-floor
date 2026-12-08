---
title: "Tools & guardrails"
description: "The 13 typed tools of the Floor Analyst and the controls that keep a public endpoint safe and honest."
---

# Tools & guardrails

## Tools { #tools }

All tools are read-only and return compact JSON (at most 120 rows to the model; 200 for
`run_sql`).

| Tool | What it does |
| --- | --- |
| `list_warehouses` | Warehouses with country, history and average daily orders over the last 90 days |
| `get_actual_orders` | History for one warehouse and date range (kept to ≤ 120 days), with holiday names |
| `get_forecast` | Test-period forecast with its 80% band and precomputed period totals, plus the Kaggle score fields; without a warehouse (or `ALL`), totals per warehouse |
| `get_model_leaderboard` | Backtest ranking on tuning or confirm origins; by default the best setup of each model family |
| `compare_models` | WMAPE and bias of 1–6 setups by warehouse, horizon week, weekday, day type, origin or month |
| `get_backtest_series` | Forecast vs actual for one backtest window and warehouse, for up to 4 setups |
| `get_feature_importance` | Gain importance of a tree model's features across its backtests |
| `explain_forecast` | Why the final forecast is what it is: the [SHAP split](../forecast/explainability.md#why-this-forecast-shap) of one warehouse-day, or a warehouse's whole test period, from the recent level through the feature families to the TFT blend, as a waterfall in orders that adds up, with the largest single features (`drivers`) and a quotable `reading`; `ALL` gives a heatmap of how much each family moves each warehouse's daily forecast |
| `get_staffing_plan` | Deterministic vs stochastic plans: headcount, cost breakdown, service level, and a precomputed `comparison` naming the cheaper plan per demand set |
| `get_roster` | Permanent workers per weekly pattern and shift for one plan and warehouse, with each pattern's days off spelled out and totals per shift |
| `run_staffing_what_if` | Bounded re-planning ([bounds](../optim/what-if.md#bounds)) |
| `describe_tables` | Tables and columns available to `run_sql` |
| `run_sql` | One guarded, read-only `SELECT` for what no other tool answers (weekday patterns, yearly totals, weather and shutdown effects, run times, staffing assumptions), drawn as a [chart](#charts). Optional `title`, `chart`, `x`, `y` and `series` choose the chart |

## Charts { #charts }

Table results carry a chart spec, `{type, x, y, series}`, that the dashboard draws above the
rows, so answers are visual first. The typed tools set theirs (warehouses
and forecast totals as bars, the leaderboard as WMAPE bars, a roster as a heatmap of days off ×
shift, a forecast explanation as a waterfall). A `waterfall` is a running total whose first and
last rows are totals; only tools whose rows add up set it, so `run_sql` can't request one. For
`run_sql`, `forecast_to_floor.agent.charts` picks one from the shape of the rows:

| Rows | Chart |
| --- | --- |
| One row | Tiles: the row's values as headline numbers |
| Only numeric columns | Scatter of the second against the first |
| A label column, one row each | Bars, or diverging bars around 0 when the measure is a bias |
| Two labels, one row per pair | Grouped bars when one label has at most 4 values, else a heatmap |
| A date column (days or `YYYY-MM` months), one row each | A line, or bars when the rows are ordered by the measure rather than by date (a ranking such as the busiest days) |
| Dates repeated per label | Up to 4 lines, then small multiples (up to 12), then a heatmap |
| Anything else | No chart: the table |

Numeric calendar columns (`year`, `month`, `dow`, `horizon`, …) and `*_id` columns count as labels,
not measures; the dashboard names weekdays and months and sorts them in calendar order. The model can ask for a chart (`line`, `bar`, `diverging`, `heatmap`, `multiples`,
`scatter`, `tiles`, or `table` for none). The request is drawn only if it fits the rows: the
columns exist, the plotted columns are numeric, each x (and series) value is one row, and the
series count fits the chart. Otherwise the picked chart is drawn and a `chart_note` tells the
model why, listing the real columns, so a wrong column name never fails the call. The arguments
are flat (`chart`, `x`, `y`, `series`) rather than a nested object, and `y` may be a single column
name, because small local models fill those more reliably. A series that adds nothing (the same
column as x) is dropped, so `y: [total_2022, total_2023]` becomes grouped bars.

In the dashboard a charted result shows the chart, its rows (under the chart when there are six or
fewer, behind *Show the rows* otherwise), the SQL behind an ad-hoc query, and an expand button
that opens the chart and the table full screen. Bars pick out the largest value, WMAPE bars get an
average line, a single line labels its peak and latest point, and a second measure on a very
different scale gets its own axis.

## Guardrails { #guardrails }

| Risk | Control |
| --- | --- |
| Off-topic use of a public endpoint | **Scope guard** middleware: a short classifier call before the agent runs; off-topic questions get a fixed reply and use no tools (the verdict is never streamed). If the classifier errors, it fails open and the agent's own scope rules apply |
| Runaway loops and cost | `ModelCallLimitMiddleware` (10 calls per run), `ToolCallLimitMiddleware` (12), per-IP rate limits (6 per minute, 60 per day) and a global daily budget (800 runs) |
| SQL misuse | `run_sql` accepts only one `SELECT` over `core`, `forecast` and `optim` (parsed with sqlglot), blocks `pg_*` and other server functions, `SELECT INTO` and locks, caps `LIMIT` at 200, and runs in a read-only transaction with a 5-second timeout |
| Prompt injection via the client | The server uses only the newest user message (text only, ≤ 1,000 characters); history, state and tools come from the server-side thread, never from the client. The dashboard's page context is cut to one line of ≤ 600 characters, labelled as data in the prompt and kept out of the stored thread |
| Made-up numbers | The system prompt requires every figure to come from a tool in the conversation, and the UI shows the tool results next to the answer |
| Explanations read as causes | `explain_forecast` returns a precomputed `reading` in attribution language; the prompt requires "the model attributes …", never "causes", and says the TFT blend isn't explained. The evaluation fails an explanation answer that says "causes" |
| Tool failures | A failing tool becomes an error message the model can react to, not a crashed run |
| Concurrent writes to a thread | One running answer per thread; a second request gets HTTP 409 |
| Reading another visitor's conversation | Threads live under a hash of an HttpOnly, `SameSite=Lax` session cookie plus the browser's thread id; a thread id alone reads an empty thread. Malformed ids are rejected |
| Keeping visitors' text | Conversations idle for a day are deleted (hourly prune, `F2F_THREAD_RETENTION_DAYS`); the chat says so, and says when runs are traced |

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
