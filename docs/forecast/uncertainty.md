---
title: "Uncertainty"
description: "A residual-based error model, interval calibration and the demand scenarios that feed the staffing model."
---

# Uncertainty

The staffing model needs demand **scenarios**, not just a point forecast. They come from the
errors the chosen setup actually made in its backtests.
Code: `forecast_to_floor.forecast.uncertainty` ([API](../reference/forecast.md#uncertainty)).

## Error model

Residuals are taken in logs, $r = \log(y / \hat y)$, from the backtests of the final ensemble, and
split into two parts:

1. **Level error** per (origin, warehouse): the mean residual over a 61-day window. Forecasts
   that start too low tend to stay too low, so this part is persistent. It is further split into
   a **common** component (the whole market moved, for example the autumn-2022 slowdown) and a
   **warehouse-specific** component, each modelled as a normal distribution.
2. **Daily noise**: the residual minus its level error, bootstrapped from the pool for the same
   horizon week.

A scenario multiplies the point forecast by

$$
\exp\!\big(\text{common} + \text{specific}_w + \text{noise}_{w,d}\big)
$$

so scenarios are correlated across days and warehouses the way real forecast errors are, which
matters for a roster that must cover all of them. The scenarios are centred on the forecast (the
historical mean bias is dropped); P10 and P90 of the scenarios give the 80% interval (500
scenarios for the final forecast, 300 in the calibration check below, 30 in the staffing model).

```mermaid
flowchart TB
    BT[("Backtest predictions<br/>10 origins")] --> R["log residuals r = log(y / ŷ)"]
    R --> L["Level error<br/>per origin × warehouse"]
    R --> N["Daily noise<br/>pooled by horizon week"]
    L --> C["Common<br/>N(μ, σ_c)"]
    L --> S["Warehouse-specific<br/>N(0, σ_s)"]
    C --> SC["Scenario = ŷ · exp(common + specific + noise)"]
    S --> SC
    N --> SC
    SC --> I["P10 · P50 · P90"]
    SC --> MILP["Staffing MILP<br/>30 scenarios"]
```

## Calibration

The error model was checked without ever scoring an origin on its own residuals:

- **tuning origins:** leave-one-origin-out: fit on the other six, measure coverage on the seventh;
- **confirm origins:** fit on the seven tuning origins, measure coverage on each confirm origin.

<figure class="fig" markdown>
![Prediction interval calibration](../assets/figures/interval-calibration-light.png#only-light){ loading=lazy }
![Prediction interval calibration](../assets/figures/interval-calibration-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 13.** Top: coverage of the nominal 80% interval for each origin. Bottom: Prague_1 in a
window the interval covers (Christmas 2022) and in one it misses (autumn 2022).
</figcaption>
</figure>

| Held-out origin | 2022-03 | 2022-05 | 2022-09 | 2022-11 | 2023-05 | 2023-07 | 2023-09 | Mean |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Coverage (tuning, LOO) | 90% | 91% | **51%** | 83% | 95% | 95% | 82% | **84%** |

| Held-out origin | 2023-03 | 2023-11 | 2024-01 | Mean |
| --- | ---: | ---: | ---: | ---: |
| Coverage (confirm) | 91% | 87% | 92% | **90%** |

Coverage is close to the nominal 80% on average and slightly conservative on the confirm origins.
The exception is **September 2022**, when demand dropped well below the level every model
anchored on; no backtest error before it looked like that. Intervals built from history cannot
anticipate a regime shift they have never seen, which is an honest limit of the method, not a bug.
