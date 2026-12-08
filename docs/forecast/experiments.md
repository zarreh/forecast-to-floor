---
title: "Experiments & results"
description: "Five rounds of backtests: families, ablations, tuning, ensembles and targeted fixes, with the selection rules and lessons learned."
---

# Experiments & results

All numbers are mean WMAPE over forecast origins (each 61-day window counts once) ± the standard
deviation across origins. **Tuning** = the 7 origins used for every decision. **Confirm** = the 3
held-back origins, scored only after the choice was fixed in Rounds 1–4. In Round 5 they were
already known, so there they act as a "not worse" gate rather than a clean holdout. The full history is in MLflow
(`make up`, then <http://localhost:5050>) and in `forecast.backtest_run`.

```mermaid
flowchart LR
    R1["Round 1<br/>5 families"] --> R2["Round 2<br/>17 ablations<br/>+ combinations"] --> R3["Round 3<br/>Optuna<br/>LGB · XGB"] --> R4["Round 4<br/>ensembles"] --> R5["Round 5<br/>targeted fixes<br/>+ seed study"] --> SEL{"Selection<br/>rule"} --> FINAL["Final refit<br/>on all history"]
```

## Round 1: model families (default settings) { #round-1-model-families }

<figure class="fig" markdown>
![Model families on the rolling-origin backtests](../assets/figures/model-leaderboard-light.png#only-light){ loading=lazy }
![Model families on the rolling-origin backtests](../assets/figures/model-leaderboard-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 6.** Tuning (grey) and confirm (red) WMAPE per setup, with ± 1 standard deviation across
origins. The dashed line is the same-weekday naive reference.
</figcaption>
</figure>

| Model | Tuning WMAPE | Worst origin | Bias | Confirm WMAPE | Fit time (7 origins) |
| --- | ---: | ---: | ---: | ---: | ---: |
| XGBoost | 5.85% ± 1.95 | 8.8% | −0.6% | 4.76% ± 1.08 | 32 s |
| LightGBM | 5.88% ± 2.01 | 8.9% | −0.3% | 4.73% ± 1.08 | 23 s |
| Temporal Fusion Transformer | 6.35% ± 1.87 | 9.9% | **+0.9%** | 6.07% ± 0.72 | 28 min (GPU) |
| AutoARIMA + regressors | 8.48% ± 3.23 | 15.5% | −0.9% | 5.97% ± 1.83 | 110 s |
| Prophet | 8.72% ± 3.59 | 13.2% | +0.1% | 7.00% ± 0.90 | 4 s |
| *Same-weekday naive (reference)* | *7.1%* | | | | |

- The global direct GBMs win clearly and are the cheapest to train.
- The TFT is competitive and errs in the **opposite direction** (it over-forecasts, the GBMs
  under-forecast), which makes it valuable in an ensemble.
- Prophet first scored 15%: yearly seasonality extrapolated wildly on warehouses with under a
  year of history (Munich +477% in one window). Switching it off below 400 days fixed it.

## Round 2: ablations (LightGBM, one change at a time) { #round-2-ablations }

<figure class="fig" markdown>
![Round 2 ablations](../assets/figures/ablations-light.png#only-light){ loading=lazy }
![Round 2 ablations](../assets/figures/ablations-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 7.** Change in tuning WMAPE against the reference LightGBM (5.88%). Teal is better, red
is worse. Only the two flagged rows were also scored on the confirm origins.
</figcaption>
</figure>

| Change vs reference | Tuning WMAPE | Δ pp |
| --- | ---: | ---: |
| Sub-origins every 7 days instead of 3 | **5.38%** | −0.50 |
| 28-day level anchor instead of 14 | 5.45% | −0.43 |
| L1 loss weighted by level (≈ WMAPE) | 5.56% | −0.32 |
| Raw target (orders, not ratio) | 5.63% | −0.25 |
| No warehouse/country features | 5.72% | −0.16 |
| No user-activity features | 5.77% | −0.11 |
| **Reference** (all features, ratio target) | 5.88% | |
| No history features | 5.85% | −0.03 |
| Sub-origins every day | 5.95% | +0.07 |
| **No year-on-year features** | 6.05% | **+0.17** (worst origin 10.7%) |
| **No holiday features** | 6.16% | **+0.28** |

Features that *help* are the ones whose removal hurts: holidays (+0.28 pp) and year-on-year lags
(+0.17 pp, and the worst origin gets much worse). Removing warehouse identifiers or user activity
even helps slightly on the tuning origins, a sign that those columns mostly add noise.

!!! danger "Lesson 1: the raw target is a trap"
    It looked fine on tuning and was more stable in autumn 2022, but on the confirm origins it
    collapsed to **8.65%** with a −7.4% bias: trees cannot extrapolate the 2023–24 growth. The
    level-normalised target is essential, and the tuning origins alone would not have shown it.

!!! warning "Lesson 2: one-factor wins do not stack"
    Round 2b combined the best changes and scored 5.53–5.84% on tuning, no better than the single
    best change (5.38%); its L1 variant scored 5.31% on confirm against 4.81% for the single
    change, and the raw-target variant repeated the confirm collapse (7.82%). Differences of 0.2–0.3 pp are about the size of the origin-to-origin noise.

Round 2b stacked the three winners (sub-origins every 7 days, a 28-day level anchor, a
level-weighted loss) and re-tested the other choices on top of them:

| Round 2b combination (all with the three winners) | Tuning WMAPE | Confirm WMAPE |
| --- | ---: | ---: |
| L1 loss (`combo_l1`) | 5.53% | 5.31% |
| L2 loss (`combo_l2`) | 5.59% | |
| Stride 10 / stride 5 | 5.59% / 5.64% | |
| Without static / without user activity | 5.68% / 5.72% | |
| XGBoost instead of LightGBM | 5.78% | |
| Raw target (`combo_raw`) | 5.84% | 7.82% |

## Round 3: Optuna tuning (tuning origins only) { #round-3-tuning }

| Setup | Trials | Tuning WMAPE | Confirm WMAPE |
| --- | ---: | ---: | ---: |
| XGBoost tuned | 40 | **5.44%** (from 5.85%) | 5.25% ± 0.58 |
| LightGBM tuned | 32 | **5.50%** (from 5.88%) | 4.84% ± 1.03 |
| *LightGBM default (for reference)* | | 5.88% | 4.73% ± 1.08 |

The search space covered tree parameters, the loss (L2, L1, Huber, level-weighted), the target
transform, recency weighting, the sub-origin stride and the level window. The best trials chose a
log-ratio target and sparse sub-origins.

<figure class="fig" markdown>
![Did the tuning gains transfer?](../assets/figures/tuning-transfer-light.png#only-light){ loading=lazy }
![Did the tuning gains transfer?](../assets/figures/tuning-transfer-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 8.** Left: every setup's change versus default LightGBM on the tuning origins (x) and on
the confirm origins (y). Right: tuned and default models side by side.
</figcaption>
</figure>

!!! danger "Lesson 3: the tuning gain did not transfer"
    Tuning cut WMAPE by 0.4 pp on the tuning origins, but on the confirm origins the tuned models
    are no better than the defaults (LightGBM 4.84% vs 4.73%; XGBoost 5.25% vs 4.76%). This is the
    textbook overfit to a validation scheme with seven origins, and the reason the selection rule
    prefers an ensemble over a single tuned model.

## Round 4: ensembles (leave-one-origin-out) { #round-4-ensembles }

Weights for each tuning origin are fitted on the other six, so the tuning score is honest.
Confirm uses weights fitted on all seven tuning origins.

<figure class="fig" markdown>
![Round 4 ensembles](../assets/figures/ensembles-light.png#only-light){ loading=lazy }
![Round 4 ensembles](../assets/figures/ensembles-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 9.** Ensemble candidates against the best single model.
</figcaption>
</figure>

| Ensemble | Weights | Tuning WMAPE | Confirm WMAPE | Confirm bias |
| --- | --- | ---: | ---: | ---: |
| **LightGBM tuned + XGBoost tuned + TFT** | equal | **5.30% ± 1.66** | **4.71% ± 0.34** | **−0.1%** |
| same three members | WMAPE-optimised | 5.35% ± 1.74 | 4.71% ± 0.41 | −0.4% |
| LightGBM tuned + XGBoost tuned | equal | 5.39% ± 1.63 | 4.96% ± 0.78 | −1.1% |
| 5 GBMs (default + tuned) + TFT | equal | 5.44% ± 1.77 | 4.55% ± 0.61 | −0.6% |
| all 7 setups incl. ARIMA, Prophet | WMAPE-optimised | 5.52% ± 2.02 | 4.77% ± 0.29 | −0.3% |

Optimised weights overfit: with only seven origins, equal weights did as well or better. Adding
the TFT to the two tuned GBMs is what removes the bias (−1.1% → −0.1%) and cuts the spread across
origins.

## Selection (Round 4) { #selection }

**Rule, fixed before the confirm origins were scored:** take the setup with the lowest tuning
WMAPE, preferring an ensemble of different model families. Result: the **equal-weight ensemble of
tuned LightGBM, tuned XGBoost and TFT**.

On the confirm origins it scored **4.71% WMAPE**, with the smallest spread of any setup (± 0.34,
against ± 1.08 for single GBMs) and almost no bias. One ensemble happened to score lower on
confirm (4.55%); switching to it would have turned confirm into a second tuning set, so the choice
stood. It was the final model until Round 5 replaced it.

## Round 5: targeted fixes { #round-5-targeted-fixes }

The Round 4 ensemble had two weak spots: the days before a holiday and Munich_1. Both are just as
visible on the tuning origins (pre-holiday days 9.5% WMAPE with −5.2% bias; Munich_1 13.4%), so
Round 5 could work on them without looking at the confirm origins. The diagnostics are in
`notebooks/02_weaknesses.py`, and a new `next_off` breakdown scores each day by the holiday that
comes next.

!!! warning "The confirm origins are no longer a clean holdout"
    Their Round 4 results were known before Round 5 started. The rule was fixed up front: choose
    on the tuning origins only, and adopt a new final model only if it is better on tuning **and**
    not worse on confirm (≤ 4.71%). The Kaggle test period stays untouched; it is the real
    out-of-sample check.

### Seed noise first

Retraining the same setup with a different random seed moved tuning WMAPE by up to 0.3 pp, as
much as most feature changes. The tuned LightGBM samples 32% of columns per tree, so adding a
column reshuffles every tree. From here on, every comparison uses the mean of two to four seeds,
and differences under 0.1 pp count as ties.

<figure class="fig" markdown>
![Seed noise](../assets/figures/seed-noise-light.png#only-light){ loading=lazy }
![Seed noise](../assets/figures/seed-noise-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 10.** Tuning WMAPE of five setups, each trained with four seeds. The open circle is
the original seed 42 run; the bar is the mean.
</figcaption>
</figure>

### Pre-holiday features (not adopted)

Two new opt-in feature groups describe the next day off: `holiday_ahead` (which holiday it is,
whether shops close, how many days away, how long the break is) and `holiday_event` (last year's
order ratio on the same day relative to that holiday, used only if it is known at the origin).

| Setup (4-seed mean) | Tuning WMAPE | Pre-holiday days |
| --- | ---: | --- |
| LightGBM tuned (reference) | 5.50% | Christmas Eve bias −16 to −20% |
| + last-year holiday effect | 5.46% | unchanged |
| + next-holiday descriptors | 5.46% | unchanged |
| XGBoost tuned (reference) | 5.52% | |
| + next-holiday descriptors | 5.58% | |

With a single seed the last-year effect looked like a 0.2 pp gain (5.30%); averaged over seeds it
is 0.04 pp. The pre-Christmas run-up also grows every year (+15–17% in 2020 and 2021, about +33% in
2022, +40% in 2023), so last year's effect always under-shoots. **Not adopted.**

### Young warehouses (adopted)

Munich_1 and Frankfurt_1 opened during the data. Four fixes were tested on both GBMs, two seeds
each: the warehouse's age at the origin, a 91-day trend (the 91-day level against the same level a quarter earlier), a
shorter recency half-life for young warehouses, and a separate model for them.

<figure class="fig" markdown>
![Features for young warehouses](../assets/figures/young-features-light.png#only-light){ loading=lazy }
![Features for young warehouses](../assets/figures/young-features-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 11.** Tuning WMAPE with seeds 42 and 1. Red bars mark the variants kept: the trend
alone for LightGBM, age and trend for XGBoost.
</figcaption>
</figure>

The trend and age features cut tuning WMAPE by 0.3–0.4 pp. Recency changes and a separate model
did not help. The gain did **not** come from Munich_1 (13.3–13.9% against 12.9–13.4%). It came
from Frankfurt_1 (7.2% → 5.4%), Brno_1 and Budapest_1 (about −0.5 pp each) and the 2022-09-15
origin (8.2% → 5.3%), where the 91-day trend picks up the autumn-2022 slowdown. Taken alone, the
members do not beat the Round 3 models on confirm (LightGBM 4.83% against 4.84%; XGBoost 5.38–5.53%
against 5.25%), the same pattern as Round 3.

### TFT with holiday look-ahead

| TFT variant | Tuning WMAPE | Worst origin | Confirm WMAPE |
| --- | ---: | ---: | ---: |
| Round 1 (182-day input) | 6.35% ± 1.87 | 9.93% | 6.07% ± 0.72 |
| **+ next-holiday inputs (182-day input)** | **5.83% ± 1.25** | **8.09%** | **5.76% ± 1.75** |
| + next-holiday inputs, 364-day input | 6.00% ± 1.20 | 7.60% | not run |

The next-holiday inputs from the `holiday_ahead` group are known in advance, so the TFT can use
them as future covariates. They improve it on both splits. A full year of look-back trains much
more slowly and is worse, so it was dropped.

### Ensembles and selection

Members: the two LightGBM-with-trend seeds, the two XGBoost-with-age-and-trend seeds, and one or
both TFTs. The new `family_mean` method gives each model family a third of the weight, split
equally across its runs, so two seeds of one model do not count double.

<figure class="fig" markdown>
![Round 5 ensembles](../assets/figures/round5-ensembles-light.png#only-light){ loading=lazy }
![Round 5 ensembles](../assets/figures/round5-ensembles-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 12.** Round 5 ensemble candidates against the Round 4 final ensemble. Tuning is
scored leave-one-origin-out.
</figcaption>
</figure>

| Ensemble | Tuning WMAPE | Tuning worst | Confirm WMAPE | Confirm bias |
| --- | ---: | ---: | ---: | ---: |
| R5 GBMs + holiday-aware TFT | 4.88% ± 1.13 | 6.52% | 4.73% ± 0.97 | −0.5% |
| **R5 GBMs + both TFTs** | **4.90% ± 1.19** | **6.53%** | **4.64% ± 0.57** | **−0.3%** |
| R5 GBMs only | 5.01% ± 1.23 | 7.10% | 4.99% ± 0.68 | −1.4% |
| R5 members, optimised weights | 5.05% ± 1.34 | 6.93% | 4.69% ± 0.77 | −0.6% |
| R5 GBMs + Round 1 TFT | 5.07% ± 1.27 | 6.82% | 4.71% ± 0.23 | −0.2% |
| R4 GBMs + holiday-aware TFT | 5.09% ± 1.45 | 7.62% | 4.70% ± 1.03 | −0.5% |
| *Round 4 final ensemble* | *5.30% ± 1.66* | *8.30%* | *4.71% ± 0.34* | *−0.1%* |

**Applying the rule.** The two top candidates are 0.02 pp apart on tuning, so they are tied. The
first, with only the holiday-aware TFT, misses the confirm gate (4.73% > 4.71%). The second,
which averages both TFTs the same way the GBMs average two seeds, passes it and is adopted: the
**equal-family ensemble of LightGBM with trend, XGBoost with age and trend, and both TFTs**
(`r5_ensembles:r5_gbm_tft_both`).

!!! note "What Round 5 bought, honestly"
    The clear gain is on the tuning origins: WMAPE 5.30% → 4.90% and the worst origin 8.3% →
    6.5%. On confirm the difference (4.71% → 4.64%, MAPE 4.76% → 4.63%) is within seed noise, and
    the confirm gate decided between two candidates that were tied on tuning. Optimised weights
    overfit again (5.05%).

## Where it still struggles { #where-it-still-struggles }

<figure class="fig" markdown>
![Where the final ensemble errs](../assets/figures/final-errors-light.png#only-light){ loading=lazy }
![Where the final ensemble errs](../assets/figures/final-errors-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 13.** WMAPE of the final ensemble by warehouse, day type, horizon week and origin;
diamonds are the bias.
</figcaption>
</figure>

| Slice (confirm origins) | WMAPE | Bias |
| --- | ---: | ---: |
| Regular days | 4.4% | +0.1% |
| Holidays | 4.2% | +0.5% |
| **Pre-holiday days** | **11.9%** | **−9.0%** |
| … before Christmas Eve · before New Year | 12.6% · 11.6% | −8.8% · −7.0% |
| Horizon weeks 1–2 | 2.8–3.1% | +0.8 to +0.9% |
| Horizon weeks 6–9 | 5.1–6.4% | −0.3 to −3.2% |
| Budapest_1 · Prague_3 · Prague_2 | 2.7% · 3.7% · 4.0% | |
| **Munich_1** | **9.6%** | **+6.0%** |

The pre-Christmas rush is still under-forecast, and Munich's fast, uneven ramp-up is still the
hardest series; Round 5 improved neither. Accuracy decays with the horizon, from 2.8% in week one
to about 6% by week six.

<figure class="fig" markdown>
![Forecast vs actual in four backtest windows](../assets/figures/backtest-windows-light.png#only-light){ loading=lazy }
![Forecast vs actual in four backtest windows](../assets/figures/backtest-windows-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 14.** Four windows: Christmas 2023 in Prague_1 (the rush is under-forecast), Easter 2023
in Budapest_1, Munich_1's ramp-up (the TFT over-shoots, the trees lag) and an autumn-2022
slowdown in Brno_1 (all models stay too high).
</figcaption>
</figure>

Round 5 tried the obvious fixes for both and they did not work (see above). What is left: a
Christmas uplift that grows with the year-on-year growth of the run-up itself, and for Munich,
drivers the data does not have, such as capacity or marketing ([Limitations](../limitations.md)).

## Final forecast

The selected ensemble was refitted on all history up to 2024-03-15 and forecast the 397 test rows
(`f2f forecast final r5_ensembles:r5_gbm_tft_both --run-name final_v2`). The submission file is
`artifacts/submissions/final_v2.csv`, and `f2f forecast submit` late-submits the latest final run
to Kaggle and stores the public and private MAPE. The Round 4 run (`final`) stays in the database
for comparison. See [Final forecast](final-forecast.md).
