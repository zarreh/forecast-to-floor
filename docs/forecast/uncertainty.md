# Forecast uncertainty

The staffing model needs demand **scenarios**, not just a point forecast. They come from the
errors the chosen setup actually made in its backtests. Code:
`forecast_to_floor.forecast.uncertainty`.

## Error model

Residuals are taken in logs, $r = \log(y / \hat y)$, and split into two parts:

1. **Level error** per (origin, warehouse): the mean residual over a 61-day window. Forecasts
   that start too low tend to stay too low, so this part is persistent. It is further split into
   a **common** component (the whole market moved, for example the autumn-2022 slowdown) and a
   **warehouse-specific** component, each modelled as a normal distribution.
2. **Daily noise**: the residual minus its level error, bootstrapped from the pool for the same
   horizon week.

A scenario multiplies the point forecast by
$\exp(\text{common} + \text{specific}_w + \text{noise}_{w,d})$. Scenarios are correlated across
days and warehouses the way real forecast errors are, which matters for a roster that must cover
all of them.

## Calibration

The 80% interval (P10 to P90 of 300 scenarios) was checked leave-one-origin-out on the tuning
backtests: the error model was fitted on the other origins and coverage measured on the held-out
one.

| Held-out origin | 2022-03 | 2022-05 | 2022-09 | 2022-11 | 2023-05 | 2023-07 | 2023-09 | Mean |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Coverage | 88% | 90% | **58%** | 76% | 94% | 95% | 84% | **84%** |

Coverage is close to the nominal 80% on average. The exception is September 2022, when demand
dropped well below the level every model anchored on; no backtest error before it looked like
that. Prediction intervals built from history cannot anticipate a regime shift they have never
seen.
