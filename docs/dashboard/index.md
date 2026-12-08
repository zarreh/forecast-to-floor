---
title: "Dashboard"
description: "A tour of the React dashboard: the Floor Analyst and its prompt gallery, overview, forecast, model lab, staffing and data, on desktop and phone."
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
        AI["Ask AI<br/>page + panel"] ~~~ OV[Overview] ~~~ FC[Forecast] ~~~ ML[Model Lab] ~~~ ST[Staffing] ~~~ DT[Data]
    end
    SPA -- "GET /api/..." --> API[FastAPI]
    SPA -- "POST /api/agent (SSE)<br/>POST /api/staffing/what-if" --> API
    API --> PG[("Postgres")]
```

## The Floor Analyst { #analyst }

The [AI analyst](../agent/index.md) is the dashboard's front door rather than a hidden side panel.
One conversation runs app-wide and shows up wherever the analyst is open, so it carries over when
you move between the panel and the full page.

| Way in | Where |
| --- | --- |
| **Ask AI page** (`/analyst`) | First item in the sidebar and the centre tab on phones: the full-height conversation, the prompt gallery and what the agent can reach |
| **Overview hero** | A question box and four starter prompts at the top of the landing page |
| **Header button and shortcut** | *Ask AI* opens the side panel; <kbd>Ctrl</kbd>/<kbd>⌘</kbd>+<kbd>K</kbd>, or <kbd>/</kbd> outside a text field, opens it and focuses the input |
| **"Ask AI" on cards** | Charts and tables send a question built from what they show: the selected warehouse, setups, backtest origin, plan or the current what-if sliders |
| **Follow-ups** | Under the latest answer, two or three next questions chosen from the tools it used |

<figure class="screen" markdown>
![Ask AI page](../assets/screens/analyst-light.png#only-light){ loading=lazy }
![Ask AI page](../assets/screens/analyst-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Ask AI page.** A question no dashboard page answers, *"What were the 10 busiest days on
record?"*, answered with one guarded SQL query. The rows are ordered by orders, so the result is
drawn as a ranking (bars, largest picked out), with the rows and the SQL a click away; *Ask next*
offers a follow-up. The gallery on the right filters by area and by *Not on the dashboard*.
</figcaption>
</figure>

**Prompt gallery.** 24 ready-made questions in four areas. The fourteen with a blue *Not on the
dashboard* badge answer things no page shows: what drives a warehouse's whole test-period
forecast and which feature families matter where (SHAP), the backtest staffing studies on actual
demand, the synthetic staffing assumptions, solver and training run times, the best WMAPE per experiment round,
the busiest days on record, weekday patterns, yearly and monthly totals, orders against snowfall, a
warehouse by weekday heatmap and blackout days. Most of these go through the guarded read-only SQL
tool and come back as charts. Every prompt was run against the agent on the local `qwen3:8b` model and its
figures checked against SQL; candidates it kept getting wrong were dropped, and five of the
beyond-dashboard questions are in the [evaluation suite](../agent/examples.md#question-bank).

**Charts on demand.** Every table the analyst gets back carries a chart: picked from the shape of
the rows, or the one the model asked for when it fits (see [Charts](../agent/tools.md#charts)).
The chat draws lines (dates or months, one per warehouse when split), bars (horizontal for
rankings and long labels, the largest picked out, an average line on WMAPE), grouped bars,
diverging bars for bias, heatmaps, small multiples, scatter plots and headline tiles for a single
row. Weekdays and months are named, shares stay percentages whether stored as fractions or not,
and a second measure on a very different scale gets its own axis. Short results show their rows
under the chart; longer ones keep them behind *Show the rows*. The expand button opens the chart and
the table full screen, and ad-hoc queries show their SQL with a copy button.

<figure class="screen" markdown>
![A chart answer: a warehouse by weekday heatmap](../assets/screens/chart-heatmap-light.png#only-light){ loading=lazy }
![A chart answer: a warehouse by weekday heatmap](../assets/screens/chart-heatmap-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**A chart the dashboard doesn't have.** *"Show average daily orders by warehouse and ISO weekday as
a heatmap"*: one guarded SQL query, drawn as a heatmap with weekdays by name. Frankfurt_1 has no
Sunday orders, so its Sunday cell is empty; Munich_1's Sundays sit well below its weekdays.
</figcaption>
</figure>

**Privacy.** Each browser's conversations are its own: they are stored under a hash of an HttpOnly
session cookie, so another visitor holding the thread id sees nothing. Conversations idle for a day
are deleted, and the note under the input says so (and says *logged for debugging* when LangSmith
tracing is on), asking visitors not to share personal information.

**Page context.** The chat shows what the analyst can see (for example *Sees: Forecast ·
Munich_1*). The current page and selection go with each question, so *"What does the forecast look
like here?"* or *"Why is this warehouse so small?"* resolve without naming the warehouse. How the
server limits that context is described under [AI analyst](../agent/index.md#design).

**Panels.** The analyst panel is docked on wide screens and slides over the page on tablets (click
outside or press <kbd>Esc</kbd> to close). Drag its left edge to resize it, between 340 px and
half the window (arrow keys, <kbd>Home</kbd> and <kbd>End</kbd> work on the focused edge;
double-click resets it), or expand it to the full Ask AI page. The width is remembered. The
sidebar collapses to an icon rail. Page grids follow the space actually left beside the panel
(CSS container queries), not the window width, so a wide panel never squeezes the KPIs.

**Phones.** A bottom tab bar holds Overview, Forecast, a raised **Ask AI** button, Staffing and
*More* (Model Lab, Data, theme, documentation, GitHub). On a phone every question opens the
full-screen Ask AI page, so the browser's back button returns to where you were. The tab bar steps
aside while you type, leaving the room to the keyboard and the input. Inputs use 16 px
text (no zoom on focus), controls are at least 40 px tall, the layout respects the notch and home
bar, and wide tables keep their first column pinned while the rest scrolls.

<figure class="screen phones" markdown>
![Overview on a phone](../assets/screens/mobile-overview-light.png#only-light){ loading=lazy }
![Overview on a phone](../assets/screens/mobile-overview-dark.png#only-dark){ loading=lazy }
![Ask AI on a phone](../assets/screens/mobile-analyst-light.png#only-light){ loading=lazy }
![Ask AI on a phone](../assets/screens/mobile-analyst-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**On a phone.** Left: the Overview opens with the analyst. Right: an answer on the Ask AI page,
with the tool's table, the answer and follow-ups, above the tab bar.
</figcaption>
</figure>

## Overview { #overview }

<figure class="screen" markdown>
![Overview page](../assets/screens/overview-light.png#only-light){ loading=lazy }
![Overview page](../assets/screens/overview-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Overview.** The analyst hero (a question box, starter prompts and what it can reach), the three
steps of the project, headline KPIs (final model, 4.64% confirm WMAPE, pending Kaggle score,
−€21.3k out-of-sample saving, 1,506 headcount), the best model of each family with its spread,
and the methodology in short.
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

**Why this forecast?** Click or tap a forecast day on the chart (or pick one; it opens on the
warehouse's first holiday) and the card below splits that day's forecast into what the model
attributes it to: a waterfall from the recent level through the model baseline and the feature
families to the TFT blend and the final forecast, in orders that add up, next to the largest single
features with their values (*Day off in the next 3 days = yes +757* on Good Friday in Prague_1). Its
**Ask AI** button asks the analyst the same question, and the selected day goes along as page
context, so *"why is this day so high?"* works too. The method is on
[Explainability](../forecast/explainability.md#why-this-forecast-shap).

<figure class="screen" markdown>
![Why this forecast? card](../assets/screens/forecast-why-light.png#only-light){ loading=lazy }
![Why this forecast? card](../assets/screens/forecast-why-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Why this forecast?** Good Friday in Prague_1: the recent pattern, the calendar and a day off in
the next three days add orders, the Easter holiday group removes some, and the TFT blend adds 256.
The axis starts above zero so steps of a few hundred orders stay visible.
</figcaption>
</figure>

<figure class="screen" markdown>
![The analyst explaining a forecast day](../assets/screens/chat-waterfall-light.png#only-light){ loading=lazy }
![The analyst explaining a forecast day](../assets/screens/chat-waterfall-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**The same split in the chat.** *"Why is Prague_1's forecast so low on 2024-04-01?"*:
`explain_forecast` returns the Easter Monday waterfall and the analyst answers in attribution
language, naming the TFT blend as unexplained.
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

## REST endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /api/health`, `/api/overview` | Liveness and the overview KPIs |
| `GET /api/warehouses`, `/actuals`, `/holidays` | History and calendar |
| `GET /api/forecast`, `/forecast/explain`, `/leaderboard`, `/origins`, `/compare`, `/backtest-series`, `/feature-importance` | Forecast and model comparison |
| `GET /api/staffing/plans`, `/evaluations`, `/roster`, `/daily` | Staffing plans and KPIs |
| `POST /api/staffing/what-if` | Bounded re-planning (rate-limited: 20 per minute, 300 per day) |
| `POST /api/agent`, `GET /api/threads/{id}` | Agent run (SSE) and thread restore |

All of them are thin wrappers over `forecast_to_floor.repository`, which is also what the agent
tools call ([API reference](../reference/platform.md)).
