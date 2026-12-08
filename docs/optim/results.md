---
title: "Results"
description: "Four staffing studies, the value of the stochastic solution, the flexibility sensitivity and a roster in practice."
---

# Results

Plans use the final forecast ensemble. Each study plans the 61 days after its origin; the
deterministic and stochastic rosters are then priced against 200 out-of-sample scenarios and, for
backtest windows, against the actual orders. Reproduce with `f2f optim study`.

<figure class="fig" markdown>
![Deterministic vs stochastic staffing plans](../assets/figures/staffing-studies-light.png#only-light){ loading=lazy }
![Deterministic vs stochastic staffing plans](../assets/figures/staffing-studies-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 18.** Left: where the stochastic plan's out-of-sample saving comes from. It saves roster
cost and pays part of it back in overtime, temps and unmet hours. Middle: permanent headcount.
Right: the saving out of sample and on the actual orders of the backtest windows.
</figcaption>
</figure>

| Study | Headcount (det → stoch) | VSS out of sample | Stochastic vs deterministic on **actual** orders |
| --- | --- | ---: | ---: |
| Test period (2024-03-16 → 05-15) | 1,552 → 1,506 | €21k (0.4%) | n/a (actuals hidden) |
| Backtest 2023-03-15 | 1,262 → 1,226 | €8k (0.2%) | −€18k (stochastic 0.4% more expensive) |
| Backtest 2023-11-15 | 1,517 → 1,462 | €11k (0.2%) | −€19k (0.3% more expensive) |
| Backtest 2024-01-14 | 1,622 → 1,589 | €16k (0.3%) | **+€63k (1.1% cheaper)** |

The stochastic plan runs a leaner permanent roster and leans on overtime and temps when demand
comes in high. Its **expected** cost is consistently lower, but **only by 0.2–0.4%**, and on real
demand it won once and lost twice, depending on which way demand surprised. Two honest readings:

- the deterministic plan stays competitive because recourse is cheap and plentiful here;
- the stochastic plan's tail is not better: for the test period its P90 cost is €6.14M against
  €6.12M for the deterministic plan, and its service level is 99.95% against 99.97%.

## When does planning for uncertainty pay?

Shrinking the recourse options (test period, 100 evaluation scenarios; `scripts/vss_sensitivity.py`)
changes the picture:

<figure class="fig" markdown>
![When does planning for uncertainty pay?](../assets/figures/staffing-flexibility-light.png#only-light){ loading=lazy }
![When does planning for uncertainty pay?](../assets/figures/staffing-flexibility-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 19.** The value of the stochastic solution (left) and the permanent headcount of each
plan (right) as overtime and the temp pool are restricted. These numbers come from the documented
output of `scripts/vss_sensitivity.py` (heavy re-solves), not from the database.
</figcaption>
</figure>

| Flexibility | Headcount (det → stoch) | Det. cost | Stoch. cost | VSS |
| --- | --- | ---: | ---: | ---: |
| Base case (2 h overtime, full temp pool) | 1,552 → 1,506 | €5.91M | €5.89M | €17k (0.3%) |
| 1 h overtime per shift | 1,555 → 1,522 | €5.94M | €5.94M | €2k (0.0%) |
| 1 h overtime, half the temp pool | 1,555 → 1,542 | €5.98M | €5.97M | €4k (0.1%) |
| **No overtime, half the temp pool** | 1,565 → **1,603** | €6.20M | €6.17M | **€27k (0.4%)** |

With flexible recourse, the stochastic roster is *leaner* than the deterministic one. Once
overtime is gone it flips to *more* permanent staff than the point-forecast plan, a hedge the
deterministic model cannot make, and its value is the highest of the four settings. **The value of a probabilistic
forecast depends on how much the operation can still adjust on the day.**

!!! note "Why the base case differs from the table above"
    The sensitivity run evaluates on 100 scenarios, the studies on 200, so the base-case VSS is
    €17k here and €21k above. Both are small relative to the €5.9M cost and well inside what the
    scenario sampling noise can move. The 1-hour-overtime rows (€2–4k) show how noisy these small
    differences are.

## A roster in practice

<figure class="fig" markdown>
![A stochastic roster in practice](../assets/figures/daily-hours-light.png#only-light){ loading=lazy }
![A stochastic roster in practice](../assets/figures/daily-hours-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 20.** Prague_1, stochastic plan for the test period. Top: hours required, rostered and
covered by overtime and temps (the axis starts at 1,800 hours). Bottom left: workers per weekly
pattern and shift. Bottom right: permanent workers present per weekday.
</figcaption>
</figure>

- Permanent workers cover a flat base of about 2,000 hours a day; overtime fills the weekly peaks and
  the holiday spikes, with a few temp and unmet hours on the busiest days.
- The roster is a weekly template: patterns like `off_motu` (Monday and Tuesday off) concentrate
  on one shift, and the number present per weekday is nearly flat, with a Friday bump, because the 21
  patterns rotate days off.
- The late shift is the largest (45% of the workload) and the night shift the smallest (15%).

## Limits of these results

- Labour parameters are synthetic, and the demand uncertainty is modelled from forecast residuals
  only; no capacity, absence or learning-curve effects.
- Seven warehouses and four studies are a small sample: the sign of the actual-demand comparison
  flips between windows, and 0.2–0.4% differences are not statistically distinguishable.
- Everything depends on the quality of the demand scenarios; see
  [Uncertainty](../forecast/uncertainty.md#calibration).
