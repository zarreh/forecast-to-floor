---
title: "Forecast-to-Floor"
description: "From a daily orders forecast to a warehouse staffing plan, with an AI analyst on top."
hide:
  - navigation
  - toc
---

<div class="hero" markdown>
<span class="eyebrow">Portfolio project · zarreh.ai</span>

# Forecast-to-Floor

<p class="lead">
Seven e-grocery warehouses need to know how many orders are coming and how many people to put on
the floor. This project answers both: a rigorously backtested demand forecast, a two-stage
stochastic staffing optimisation built on it, and an AI analyst that explains every number from
the database, down to why each forecast day is what it is.
</p>

<p class="actions" markdown>
[Read the results](forecast/experiments.md){ .md-button .md-button--primary }
[See the dashboard](dashboard/index.md){ .md-button }
[Reproduce it](reproduce.md){ .md-button }
</p>
</div>

Built on the [Rohlik Orders Forecasting Challenge](https://www.kaggle.com/competitions/rohlik-orders-forecasting-challenge)
(Kaggle, 2024): daily orders of seven warehouses in Czechia, Germany and Hungary from December
2020 to March 2024, and a hidden 61-day test period from 16 March to 15 May 2024.

## Results at a glance

<div class="kpis" markdown>
<div class="kpi accent" markdown>
<span class="kpi-label">Confirm WMAPE</span>
<span class="kpi-value">4.64%</span>
<span class="kpi-note">± 0.57 over 3 held-back origins · bias −0.3%</span>
</div>
<div class="kpi" markdown>
<span class="kpi-label">Tuning WMAPE</span>
<span class="kpi-value">4.90%</span>
<span class="kpi-note">± 1.19 over 7 origins · scored leave-one-origin-out</span>
</div>
<div class="kpi" markdown>
<span class="kpi-label">Kaggle-style MAPE</span>
<span class="kpi-value">4.63%</span>
<span class="kpi-note">on the confirm origins: an estimate, not a leaderboard score</span>
</div>
<div class="kpi" markdown>
<span class="kpi-label">Late submission</span>
<span class="kpi-value">Pending</span>
<span class="kpi-note">The real test score is not known yet</span>
</div>
<div class="kpi accent" markdown>
<span class="kpi-label">Stochastic vs deterministic plan</span>
<span class="kpi-value">€21.3k</span>
<span class="kpi-note">0.4% cheaper out of sample · 1,552 → 1,506 permanent workers</span>
</div>
<div class="kpi" markdown>
<span class="kpi-label">When flexibility shrinks</span>
<span class="kpi-value">€27k</span>
<span class="kpi-note">value of the stochastic plan with no overtime and half the temps (0.4%)</span>
</div>
<div class="kpi" markdown>
<span class="kpi-label">Floor Analyst</span>
<span class="kpi-value">18 / 18</span>
<span class="kpi-note">evaluation cases pass · 13 typed tools, guarded SQL</span>
</div>
<div class="kpi" markdown>
<span class="kpi-label">Single source of truth</span>
<span class="kpi-value">1 DB</span>
<span class="kpi-note">Postgres: 5 schemas feed the API, agent and dashboard</span>
</div>
</div>

<figure class="fig" markdown>
![Model families on the rolling-origin backtests](assets/figures/model-leaderboard-light.png#only-light){ loading=lazy }
![Model families on the rolling-origin backtests](assets/figures/model-leaderboard-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Final model.** An ensemble that gives a third each to LightGBM, XGBoost (both tuned, with a
trend feature, two seeds each) and the Temporal Fusion Transformer (two variants). It beats every
single model on both the tuning and the held-back origins. [Details](forecast/experiments.md).
</figcaption>
</figure>

## How it fits together

```mermaid
flowchart TB
    subgraph DATA["1 · Data"]
        direction LR
        K["Kaggle CSVs"] --> L["f2f data fetch<br/>f2f db load"] --> C[("Postgres<br/>core")]
    end
    subgraph FCST["2 · Forecast"]
        direction LR
        B["Rolling-origin backtests<br/>5 model families"] --> E["Ensemble<br/>+ final refit"] --> S["Error model<br/>demand scenarios"]
        E --> X["TreeSHAP<br/>per forecast day"]
    end
    subgraph OPT["3 · Optimise"]
        direction LR
        M["Two-stage MILP<br/>Pyomo + HiGHS"] --> O[("Postgres<br/>optim")]
    end
    subgraph EXPL["4 · Explain"]
        direction LR
        API["FastAPI<br/>REST + AG-UI"] --> D["React<br/>dashboard"]
        API --> A["Floor Analyst<br/>13 tools"]
    end
    DATA --> FCST --> OPT --> EXPL
```

Every stage reads and writes Postgres, so the dashboard, the API and the agent all quote the same
numbers, and every result can be traced back to an experiment run in MLflow.

## Where to go next

<div class="grid cards" markdown>

-   :material-database-search:{ .lg .middle } **Problem & data**

    ---

    The business question, the dataset, what is known ahead and what is not, and the database.

    [:octicons-arrow-right-24: Problem & data](data/index.md)

-   :material-chart-timeline-variant:{ .lg .middle } **Forecasting**

    ---

    Rolling-origin methodology, features, five model families, four experiment rounds, intervals.

    [:octicons-arrow-right-24: Forecasting](forecast/index.md)

-   :material-calculator-variant:{ .lg .middle } **Optimization**

    ---

    The two-stage staffing MILP, out-of-sample value of the stochastic solution, what-if analysis.

    [:octicons-arrow-right-24: Optimization](optim/index.md)

-   :material-robot-outline:{ .lg .middle } **AI analyst**

    ---

    A LangGraph agent with typed tools, a scope guard and read-only SQL, plus real transcripts.

    [:octicons-arrow-right-24: AI analyst](agent/index.md)

-   :material-view-dashboard-outline:{ .lg .middle } **Dashboard**

    ---

    A tour of the React app with screenshots: overview, forecast, model lab, staffing, data.

    [:octicons-arrow-right-24: Dashboard](dashboard/index.md)

-   :material-wrench-outline:{ .lg .middle } **Engineering**

    ---

    Repository layout, configuration, CLI, migrations, Docker deployment and testing.

    [:octicons-arrow-right-24: Engineering](engineering/index.md)

</div>

!!! warning "Scope and honesty"
    - **Labour costs are synthetic.** Rohlik's wages, productivity and capacities are not public.
      The staffing model uses documented placeholders in `configs/optim.yaml`; the method is the
      point, the euro amounts are illustrative.
    - **The Kaggle test actuals are hidden.** The test period was never used for tuning or
      selection. The 4.63% MAPE above is measured on backtest origins; the real score will come
      from a late submission that is still pending. For context, the competition's private
      leaderboard winner scored 3.60% MAPE and the top eight scored 3.60–3.98%.
    - **Backtests are not guarantees.** See [Limitations](limitations.md).
