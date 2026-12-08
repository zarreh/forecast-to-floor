---
title: "Optimization"
description: "A two-stage stochastic staffing model that turns the forecast and its uncertainty into a roster."
---

# Staffing optimisation

The forecast says how many orders are coming. The staffing model decides **who works when** so
those orders get picked and packed at the lowest cost, and it does that knowing the forecast is
uncertain. Code: `forecast_to_floor.optim` ([API](../reference/optim.md)).

!!! warning "Synthetic assumptions"
    Rohlik's labour data is not public. Productivity, wages, shift shares, premiums and capacities
    are plausible placeholders, all in `configs/optim.yaml` and generated with a fixed seed
    (`f2f optim params`). The method is the point; the euro amounts are illustrative.

## Two decisions, two time scales

A roster is a commitment made weeks ahead; overtime, temps and unmet work are decided on the day,
once demand is known. That is a textbook **two-stage stochastic program** with recourse.

```mermaid
flowchart TB
    F[Point forecast<br/>+ error model] --> SC["Demand scenarios ξ<br/>30 for planning · 200 for evaluation"]
    SC --> S1
    subgraph S1["Stage 1 · here and now"]
        Y["Weekly roster y[w,p,s]<br/>integer workers per pattern and shift"]
    end
    Y --> S2
    subgraph S2["Stage 2 · each day, per scenario"]
        OT[Overtime o]
        TMP[Temp hours t]
        UN[Unmet hours u]
    end
    S2 --> COST["Cost = roster + E[overtime + temps + unmet]"]
    Y --> COST
```

- **Deterministic plan:** one scenario, the point forecast.
- **Stochastic plan:** 30 scenarios sampled from the forecast error model, equal probabilities.
- **Out-of-sample evaluation:** each roster is frozen and priced against 200 *fresh* scenarios,
  and, for backtest windows, against the actual orders. The saving of the stochastic roster is the
  **value of the stochastic solution (VSS)**.

## Headline results

| | Deterministic | Stochastic |
| --- | ---: | ---: |
| Permanent headcount (test period) | 1,543 | **1,487** |
| Expected out-of-sample cost | €5.875M | **€5.858M** (−€16.8k, −0.3%) |
| Roster cost | €5.462M | €5.257M |
| Overtime cost | €0.367M | €0.529M |
| Service level (share of hours covered) | 99.96% | 99.93% |

The stochastic plan runs a leaner permanent roster and leans on overtime and temps when demand
comes in high. The gain is small when recourse is cheap and plentiful, and it grows as recourse
shrinks ([Results](results.md)).

<div class="grid cards" markdown>

-   :material-function-variant: **[Formulation](formulation.md)**

    From orders to hours, the assumptions table and the full model.

-   :material-chart-box-outline: **[Results](results.md)**

    Four studies, the flexibility sensitivity and a roster in practice.

-   :material-tune-variant: **[What-if analysis](what-if.md)**

    Bounded re-planning in the dashboard and the agent, and the limits of synthetic data.

</div>
