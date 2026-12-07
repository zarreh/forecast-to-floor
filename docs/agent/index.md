# Floor Analyst (AI agent)

An assistant that answers questions about the forecasts, the model comparison and the staffing
plans, and runs what-if scenarios. Every number it quotes comes from a tool call against the
project database. Code: `forecast_to_floor.agent`, served by `forecast_to_floor.api`.

```mermaid
flowchart LR
    U[Browser<br/>assistant-ui] -- AG-UI over SSE --> A[FastAPI /api/agent]
    A --> G{Scope guard}
    G -- off-topic --> R[Polite refusal]
    G -- in scope --> L[LangChain agent<br/>LangGraph runtime]
    L <--> T[Typed tools]
    T --> DB[(Postgres<br/>core · forecast · optim)]
    T --> O[Staffing what-if<br/>Pyomo + HiGHS]
    L <--> C[(Checkpointer<br/>app schema)]
```

## Design

| Concern | Choice |
| --- | --- |
| Framework | LangChain 1.x `create_agent` on the LangGraph runtime, with middleware |
| Model | Any `init_chat_model` provider: OpenAI by default (`F2F_LLM_PROVIDER`, `F2F_LLM_MODEL`); local development uses Ollama (`qwen3:8b`) |
| Tools | 12 typed, read-only tools (below); results are compact JSON that the UI also renders as charts and tables |
| Memory | Conversation threads in Postgres (`AsyncPostgresSaver`, `app` schema). No long-term memory |
| Streaming | AG-UI events over SSE (`ag-ui-langgraph`), consumed by assistant-ui in the React app |

## Tools

| Tool | What it does |
| --- | --- |
| `list_warehouses` | Warehouses with country, history and recent volume |
| `get_actual_orders` | History for one warehouse and date range |
| `get_forecast` | Test-period forecast with its 80% band, plus the Kaggle score |
| `get_model_leaderboard` | Backtest ranking, by default the best setup of each model family |
| `compare_models` | WMAPE and bias by warehouse, horizon week, weekday, day type, origin or month |
| `get_backtest_series` | Forecast vs actual for one backtest window |
| `get_feature_importance` | Gain importance of a tree model |
| `get_staffing_plan`, `get_roster` | Deterministic vs stochastic plans, their costs and rosters |
| `run_staffing_what_if` | Bounded re-planning (see [Staffing](../optim/staffing.md#what-if-analysis)) |
| `describe_tables`, `run_sql` | Last resort: a guarded ad-hoc `SELECT` |

Setup names are forgiving: a model family (`tft`, `lightgbm`) resolves to its best run, so the
model doesn't have to know experiment labels.

## Guardrails

| Risk | Control |
| --- | --- |
| Off-topic use of a public endpoint | **Scope guard** middleware: a short classifier call before the agent runs; off-topic questions get a fixed reply and use no tools (its verdict is never streamed) |
| Runaway loops and cost | `ModelCallLimitMiddleware` (10 calls per run), `ToolCallLimitMiddleware` (12), per-IP rate limits (6/min, 60/day) and a global daily budget |
| SQL misuse | `run_sql` accepts only one `SELECT` over `core`, `forecast` and `optim` (parsed with sqlglot), blocks `pg_*` and other server functions, `SELECT INTO` and locks, caps `LIMIT` at 200, and runs in a read-only transaction with a 5-second timeout |
| Prompt injection via the client | The server uses only the newest user message (text only, ≤ 1,000 characters); history, state and tools come from the server-side thread, never from the client |
| Made-up numbers | The system prompt requires every figure to come from a tool in the conversation, and the UI shows the tool results next to the answer |
| Concurrent writes to a thread | One running answer per thread; a second request gets HTTP 409 |

## Evaluation

`make eval` runs a question bank (`evals/questions.yaml`) against the live agent. Each case
checks the tools called and that the expected figures (read from the database at test time)
appear in the answer.
