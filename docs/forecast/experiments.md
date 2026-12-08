---
title: "Experiments & results"
description: "Four rounds of backtests: families, ablations, tuning and ensembles, with the selection rule and lessons learned."
---

# Experiments & results

All numbers are mean WMAPE over forecast origins (each 61-day window counts once) ± the standard
deviation across origins. **Tuning** = the 7 origins used for every decision. **Confirm** = the 3
held-back origins, scored only after the choice was fixed. The full history is in MLflow
(`make up`, then <http://localhost:5050>) and in `forecast.backtest_run`.

```mermaid
flowchart LR
    R1["Round 1<br/>5 families"] --> R2["Round 2<br/>17 ablations<br/>+ combinations"] --> R3["Round 3<br/>Optuna<br/>LGB · XGB"] --> R4["Round 4<br/>ensembles"] --> SEL{"Selection<br/>rule"} --> FINAL["Final refit<br/>on all history"]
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

## Selection

**Rule, fixed before the confirm origins were scored:** take the setup with the lowest tuning
WMAPE, preferring an ensemble of different model families. Result: the **equal-weight ensemble of
tuned LightGBM, tuned XGBoost and TFT**.

On the confirm origins it scored **4.71% WMAPE**, with the smallest spread of any setup (± 0.34,
against ± 1.08 for single GBMs) and almost no bias. One ensemble happened to score lower on
confirm (4.55%); switching to it would have turned confirm into a second tuning set, so the choice
stands.

## Where it still struggles { #where-it-still-struggles }

<figure class="fig" markdown>
![Where the final ensemble errs](../assets/figures/final-errors-light.png#only-light){ loading=lazy }
![Where the final ensemble errs](../assets/figures/final-errors-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 10.** WMAPE of the final ensemble by warehouse, day type, horizon week and origin;
diamonds are the bias.
</figcaption>
</figure>

| Slice (confirm origins) | WMAPE | Bias |
| --- | ---: | ---: |
| Regular days | 4.5% | +0.4% |
| Holidays | 4.4% | +0.6% |
| **Pre-holiday days** | **12.1%** | **−8.9%** |
| Horizon weeks 1–2 | 3.0–3.1% | +1.2% |
| Horizon weeks 6–9 | 5.0–6.5% | −0.1 to −2.9% |
| Budapest_1 · Prague_3 · Prague_2 | 2.8% · 3.6% · 4.0% | |
| **Munich_1** | **10.1%** | **+5.3%** |

The pre-Christmas rush is under-forecast, and Munich's fast, uneven ramp-up is the hardest
series. Accuracy decays with the horizon, from 3.0% in week one to about 6% by week six.

<figure class="fig" markdown>
![Forecast vs actual in four backtest windows](../assets/figures/backtest-windows-light.png#only-light){ loading=lazy }
![Forecast vs actual in four backtest windows](../assets/figures/backtest-windows-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 11.** Four windows: Christmas 2023 in Prague_1 (the rush is under-forecast), Easter 2023
in Budapest_1, Munich_1's ramp-up (the TFT over-shoots, the trees lag) and an autumn-2022
slowdown in Brno_1 (all models stay too high).
</figcaption>
</figure>

Both weaknesses are the obvious next steps: a dedicated pre-holiday uplift feature and a
recency-weighted model for Munich ([Limitations](../limitations.md)).

## Final forecast

The selected ensemble was refitted on all history up to 2024-03-15 and forecast the 397 test rows
(`f2f forecast final r4_ensembles:ens_gbm_tft_mean`). The submission file is
`artifacts/submissions/final.csv`, and `f2f forecast submit` late-submits it to Kaggle and stores
the public and private MAPE. See [Final forecast](final-forecast.md).
