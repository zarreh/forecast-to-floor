---
title: "AI analyst"
description: "The Floor Analyst: a LangGraph agent that answers from the project database through typed tools."
---

# Floor Analyst (AI agent)

An assistant that answers questions about the forecasts, the model comparison and the staffing
plans, and runs what-if scenarios. **Every number it quotes comes from a tool call against the
project database**, and the UI draws the same tool results as charts and tables next to the
answer. Code: `forecast_to_floor.agent`, served by `forecast_to_floor.api`
([API](../reference/agent.md)).

## Architecture

```mermaid
flowchart TB
    U["Browser<br/>assistant-ui"] -- "AG-UI events over SSE" --> A["FastAPI<br/>POST /api/agent"]
    A --> RL{"Rate limit +<br/>input checks"}
    RL --> G{"Scope guard<br/>(classifier call)"}
    G -- off-topic --> R["Fixed polite refusal<br/>no tools used"]
    G -- in scope --> L["LangChain agent<br/>LangGraph runtime"]
    L <--> T["13 typed tools"]
    L <--> C[("Checkpointer<br/>app schema")]
    T --> DB[("Postgres<br/>core · forecast · optim")]
    T --> O["Staffing what-if<br/>Pyomo + HiGHS"]
```

A single question flows through the system like this:

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant UI as Browser
    participant API as FastAPI + guard
    participant AG as Agent (LLM)
    participant TL as Tools + Postgres
    User->>UI: "What if demand is +10% in Prague_1?"
    UI->>API: POST /api/agent (newest message only)
    API->>API: limits, then classify IN / OUT
    API->>AG: run with server-side thread state
    AG->>TL: run_staffing_what_if(Prague_1, 1.1)
    TL-->>AG: compact JSON result
    AG-->>UI: streamed tool result (rendered as a chart)
    AG-->>UI: streamed answer quoting the result
```

## Design

| Concern | Choice |
| --- | --- |
| Framework | LangChain 1.x `create_agent` on the LangGraph runtime, with middleware |
| Model | Any `init_chat_model` provider: OpenAI by default (`F2F_LLM_PROVIDER`, `F2F_LLM_MODEL`, `gpt-4.1-mini`); local development uses Ollama (`qwen3:8b`) |
| Tools | 13 typed, read-only tools ([list](tools.md)); results are compact JSON, with summary fields first so a truncated context keeps what matters |
| Memory | Conversation threads in Postgres (`AsyncPostgresSaver`, `app` schema), stored under a hash of the browser's session cookie and deleted after a day without activity. No long-term memory |
| Charts | Table results carry a chart spec picked from the rows' shape or requested by the model and checked against the rows ([Charts](tools.md#charts)) |
| Explanations | `explain_forecast` reads the stored SHAP split of the final forecast ([Explainability](../forecast/explainability.md#why-this-forecast-shap)): a waterfall for a day or a warehouse's period, a heatmap across warehouses |
| Observability | Optional [LangSmith tracing](../engineering/configuration.md#langsmith): runs named, tagged by model, with thread and page metadata |
| Streaming | AG-UI events over SSE (`ag-ui-langgraph`), consumed by assistant-ui in the React app |
| Prompt | A short system prompt (`agent/prompt.md`): what the project is, eight rules (every number from a tool, no arithmetic over rows, lead with the answer, stay in scope, report limits, attribution not causation) and a compact data map, so ad-hoc questions become one aggregate `run_sql` query instead of a long daily series |
| Page context | The dashboard sends what the user is looking at (page and selection, e.g. *Forecast; warehouse: Munich_1*) in the AG-UI `context` field. The API reduces it to one capped line (≤ 4 items, ≤ 200 characters each, ≤ 600 in total, no control characters) and a middleware appends it to the system prompt **for that run only**, so it never enters the stored thread |
| Terminology | Setup names are forgiving: `tft` or `lightgbm` resolves to its best run, so the model need not know experiment labels |

## Why this design

- **Typed tools instead of free-form SQL.** The common questions (leaderboard, breakdowns,
  forecast, plans, what-if) have a purpose-built tool that returns exactly the right slice with
  precomputed totals. Ad-hoc SQL covers the rest (weekday patterns, yearly growth, weather
  effects) as one aggregate query, and is heavily constrained.
- **The same payload feeds the UI.** Each tool result has a `kind` (`table`, `timeseries`,
  `grouped_bar`, `backtest`, `staffing`, `what_if` …) that the dashboard renders, so the chart next
  to an answer is built from the numbers the tool returned, never from the model's text.
- **Server-side state.** The server keeps the thread; a client cannot inject history, tools or
  state ([Tools & guardrails](tools.md#guardrails)).
- **Page context is a hint, not an input.** It lets *"why is this so high?"* resolve to the chart
  on screen, but it is labelled as data in the prompt, never passed to a tool, and the rule that
  every number comes from a tool call still applies. A client could write anything there, which is
  no more than it could type into the question itself.

<div class="grid cards" markdown>

-   :material-tools: **[Tools & guardrails](tools.md)**

    The 13 tools and the controls around them.

-   :material-clipboard-check-outline: **[Evaluation & examples](examples.md)**

    The question bank and real transcripts, including a failure.

</div>
