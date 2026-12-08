---
title: "What-if analysis"
description: "Bounded staffing re-planning from the dashboard and the agent, and the limits of synthetic data."
---

# What-if analysis

`run_what_if` re-plans the test period with bounded overrides and compares the result with the
baseline plan built from the same forecast and default parameters. It is exposed three ways:

=== "Dashboard"

    The *Staffing* page has a **What-if re-plan** panel: pick warehouses, move sliders, press
    *Run what-if*, and read cost change, headcount, cost per order and a plan-detail table
    ([Dashboard tour](../dashboard/index.md#staffing)).

=== "REST API"

    ```bash
    curl -s localhost:8090/api/staffing/what-if \
      -H 'content-type: application/json' \
      -d '{"warehouses": ["Prague_1"], "demand_multiplier": 1.1}'
    ```

=== "Agent"

    The `run_staffing_what_if` tool accepts the same parameters; the answer quotes the tool result
    ([Evaluation & examples](../agent/examples.md)).

## Bounds

| Override | Range |
| --- | --- |
| Demand multiplier | 0.7–1.5 |
| Minutes-per-order multiplier (productivity) | 0.7–1.3 |
| Wage multiplier | 0.8–1.5 |
| Overtime premium | 1.0–2.5× base wage |
| Temp premium | 1.0–3.0× base wage |
| Unmet-hour penalty | 1.0–10× base wage |
| Max overtime hours per worker per shift | 0–4 |
| Temp capacity multiplier | 0–3 |

The bounds keep the public demo fast and the answers meaningful. A request outside them is
rejected with a validation error (`extra="forbid"` on the request model), and the agent explains
the bounds instead of guessing.

## A worked example

*What happens to the staffing cost if demand is 10% higher at Prague_1?* The tool re-solves the
deterministic plan for Prague_1 only (about a second) and returns, for the test period:

| | Baseline | Scenario (+10% demand) | Change |
| --- | ---: | ---: | ---: |
| Total cost | €1,300,564 | €1,430,902 | +€130,338 (+10.0%) |
| Permanent headcount | 384 | 418 | +34 |
| Required hours | 135,308 | 148,839 | +13,531 |
| Overtime hours | 2,664 | 4,076 | +1,412 |
| Cost per order | €2.147 | €2.147 | 0 |

Cost scales one-for-one with demand because the roster re-optimises, and overtime absorbs a small
share of the extra work. Cost per order stays flat, which is what a linear labour model should
give; with a binding temp pool or a tighter overtime limit it would not.

## Limits of synthetic data

- The euro amounts depend on wages, productivity and premiums that are **placeholders**, so
  absolute costs are illustrative. *Relative* effects (the +10% above, the flexibility
  sensitivity) are the meaningful outputs.
- What-if re-plans use the **deterministic** plan for speed; the stochastic comparison lives in
  the studies ([Results](results.md)).
- No labour-market realism: no hiring lead time, absence, training, shift-change costs or union
  rules. Adding them changes the numbers, not the method.
