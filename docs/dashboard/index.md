---
title: "Dashboard"
description: "A tour of the React dashboard: overview, forecast, model lab, staffing and data, with the analyst panel."
---

# Dashboard

A React single-page app served by the same FastAPI process as the agent (`make serve`, default
<http://localhost:8090>). It reads the REST endpoints under `/api` and renders the agent's tool
results with the same chart components. The visual language (white and `#15191e` surfaces, one red
accent `#e51636`, Inter, hairline borders, amber dashed lines for holidays) is shared with the
figures in this documentation.

**Stack:** React 19, TypeScript, Vite, Tailwind CSS 4, Recharts, assistant-ui with the AG-UI
runtime. `npm run check` runs the type-check, lint and Vitest unit tests.

```mermaid
flowchart TB
    subgraph SPA["React app"]
        direction LR
        OV[Overview] ~~~ FC[Forecast] ~~~ ML[Model Lab] ~~~ ST[Staffing] ~~~ DT[Data] ~~~ CH["Analyst<br/>panel"]
    end
    SPA -- "GET /api/..." --> API[FastAPI]
    SPA -- "POST /api/agent (SSE)<br/>POST /api/staffing/what-if" --> API
    API --> PG[("Postgres")]
```

## Overview { #overview }

<figure class="screen" markdown>
![Overview page](../assets/screens/overview-light.png#only-light){ loading=lazy }
![Overview page](../assets/screens/overview-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Overview.** The three steps of the project, headline KPIs (final model, 4.64% confirm WMAPE,
pending Kaggle score, −€21.3k out-of-sample saving, 1,506 headcount), the best model of each
family with its spread, and the methodology in short.
</figcaption>
</figure>

## Forecast { #forecast }

<figure class="screen" markdown>
![Forecast page](../assets/screens/forecast-light.png#only-light){ loading=lazy }
![Forecast page](../assets/screens/forecast-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Forecast.** Per-warehouse history with the test-period forecast and its 80% band, holiday
markers and a totals table (click a row to chart it).
</figcaption>
</figure>

## Model Lab { #model-lab }

<figure class="screen" markdown>
![Model Lab page](../assets/screens/models-light.png#only-light){ loading=lazy }
![Model Lab page](../assets/screens/models-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Model Lab.** The backtest leaderboard on tuning or confirm origins, a breakdown comparison of up
to six setups (warehouse, horizon week, weekday, day type, origin, month) and feature importance.
</figcaption>
</figure>

<figure class="screen" markdown>
![Backtest window explorer](../assets/screens/models-explorer-light.png#only-light){ loading=lazy }
![Backtest window explorer](../assets/screens/models-explorer-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Backtest window explorer.** One 61-day window after an origin: actual orders against each
setup's forecast, with holidays marked.
</figcaption>
</figure>

## Staffing { #staffing }

<figure class="screen" markdown>
![Staffing page](../assets/screens/staffing-light.png#only-light){ loading=lazy }
![Staffing page](../assets/screens/staffing-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Staffing.** Deterministic against stochastic plan: cost components evaluated on forecast
scenarios and on actual demand, headcount, and service level.
</figcaption>
</figure>

<figure class="screen" markdown>
![Plan detail and what-if re-plan](../assets/screens/staffing-whatif-light.png#only-light){ loading=lazy }
![Plan detail and what-if re-plan](../assets/screens/staffing-whatif-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Plan detail and what-if.** The weekly roster behind a plan (workers per pattern and shift) and
the *What-if re-plan* panel: bounded sliders for demand, productivity, wages, overtime and temp
terms; the example shows +10% demand at Prague_1 (+€130.5k, +36 workers). See
[What-if analysis](../optim/what-if.md).
</figcaption>
</figure>

## Data { #data }

<figure class="screen" markdown>
![Data page](../assets/screens/data-light.png#only-light){ loading=lazy }
![Data page](../assets/screens/data-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Data.** The seven warehouses with country, history and recent volume, and weekly orders by
warehouse.
</figcaption>
</figure>

## Ask the analyst { #analyst }

<figure class="screen" markdown>
![Analyst welcome](../assets/screens/chat-welcome-light.png#only-light){ loading=lazy }
![Analyst welcome](../assets/screens/chat-welcome-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Floor Analyst.** A side panel on every page with suggested questions. Answers stream over
AG-UI, tool calls appear as steps, and tool results render as charts and tables
([Evaluation & examples](../agent/examples.md)).
</figcaption>
</figure>

## REST endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /api/health`, `/api/overview` | Liveness and the overview KPIs |
| `GET /api/warehouses`, `/actuals`, `/holidays` | History and calendar |
| `GET /api/forecast`, `/leaderboard`, `/origins`, `/compare`, `/backtest-series`, `/feature-importance` | Forecast and model comparison |
| `GET /api/staffing/plans`, `/evaluations`, `/roster`, `/daily` | Staffing plans and KPIs |
| `POST /api/staffing/what-if` | Bounded re-planning (rate-limited: 20 per minute, 300 per day) |
| `POST /api/agent`, `GET /api/threads/{id}` | Agent run (SSE) and thread restore |

All of them are thin wrappers over `forecast_to_floor.repository`, which is also what the agent
tools call ([API reference](../reference/platform.md)).
