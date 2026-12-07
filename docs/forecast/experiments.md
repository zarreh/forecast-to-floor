# Experiments and results

All numbers are mean WMAPE over forecast origins (each 61-day window counts once), ± the standard
deviation across origins. **Tuning** = 7 origins used for every decision. **Confirm** = 3
held-back origins, scored only after the choice was fixed. The full history is in MLflow
(`make up`, then <http://localhost:5050>) and in `forecast.backtest_run`.

## Round 1: model families (default settings)

| Model | Tuning WMAPE | Worst origin | Bias | Confirm WMAPE | Fit time (7 origins) |
| --- | ---: | ---: | ---: | ---: | ---: |
| XGBoost | 5.85% ± 1.95 | 8.8% | −0.6% | 4.76% ± 1.08 | 32 s |
| LightGBM | 5.88% ± 2.01 | 8.9% | −0.3% | 4.73% ± 1.08 | 23 s |
| Temporal Fusion Transformer | 6.35% ± 1.87 | 9.9% | **+0.9%** | 6.07% ± 0.72 | 28 min (GPU) |
| AutoARIMA + regressors | 8.48% ± 3.23 | 15.5% | −0.9% | 5.97% ± 1.83 | 110 s |
| Prophet | 8.72% ± 3.59 | 13.2% | +0.1% | 7.00% ± 0.90 | 4 s |
| *Same-weekday naive (reference)* | *7.1%* | | | | |

- The global direct GBMs win clearly, and they're the cheapest to train.
- TFT is competitive and errs in the **opposite direction** (it over-forecasts while the GBMs
  under-forecast), which makes it valuable in an ensemble.
- Prophet first scored 15%: on warehouses with under a year of history, yearly seasonality
  extrapolated wildly (Munich +477% in one window). Switching yearly seasonality off below
  400 days of history fixed it.

## Round 2: ablations (LightGBM, one change at a time)

| Change vs reference | Tuning WMAPE | Δ |
| --- | ---: | ---: |
| Sub-origins every 7 days instead of 3 | **5.38%** | −0.50 |
| 28-day level anchor instead of 14 | 5.45% | −0.43 |
| L1 loss weighted by level (= WMAPE) | 5.56% | −0.32 |
| Raw target (orders, not ratio) | 5.63% | −0.25 |
| No warehouse/country features | 5.72% | −0.16 |
| No user-activity features | 5.77% | −0.11 |
| **Reference** (all features, ratio target) | 5.88% | |
| No history features | 5.85% | −0.03 |
| Sub-origins every day | 5.95% | +0.07 |
| **No year-on-year features** | 6.05% | **+0.17** (worst origin 10.7%) |
| **No holiday features** | 6.16% | **+0.28** |

Two lessons:

1. **The raw target is a trap.** It looked fine on tuning and was more stable in autumn 2022,
   but on the confirm origins it collapsed to **8.65%** with a −7.4% bias, because trees can't
   extrapolate the 2023–24 growth. The level-normalised target is essential.
2. **One-factor wins don't stack.** Combining the best changes (Round 2b) scored 5.53–5.59%,
   no better than the single best change. Differences of 0.2–0.3 points are about the size of
   the origin-to-origin noise, which is what joint tuning is for.

## Round 3: Optuna tuning (tuning origins only)

| Setup | Trials | Tuning WMAPE | Confirm WMAPE |
| --- | ---: | ---: | ---: |
| XGBoost tuned | 40 | **5.44%** (from 5.85%) | 5.25% ± 0.58 |
| LightGBM tuned | 32 | **5.50%** (from 5.88%) | 4.84% ± 1.03 |
| *LightGBM default (for reference)* | | 5.88% | 4.73% ± 1.08 |

The search space covered tree parameters, the loss (L2, L1, Huber, level-weighted), target
transform, recency weighting, sub-origin stride and level window. The best trials chose a
log-ratio target and sparse sub-origins.

**The tuning gain did not transfer.** On the confirm origins the tuned models are no better
than the defaults. This is the textbook overfit to a validation scheme, and the reason the
selection rule below prefers an ensemble.

A TFT variant with a one-year look-back was time-boxed and stopped: it did not finish within
budget on a shared 8 GB laptop GPU.

## Round 4: ensembles (leave-one-origin-out)

Weights for each tuning origin are fitted on the other six, so the tuning score is honest.
Confirm uses weights fitted on all seven tuning origins.

| Ensemble | Weights | Tuning WMAPE | Confirm WMAPE | Confirm bias |
| --- | --- | ---: | ---: | ---: |
| **LightGBM tuned + XGBoost tuned + TFT** | equal | **5.30% ± 1.66** | **4.71% ± 0.34** | **−0.1%** |
| same three members | WMAPE-optimised | 5.35% ± 1.74 | 4.71% ± 0.41 | −0.4% |
| LightGBM tuned + XGBoost tuned | equal | 5.39% ± 1.63 | 4.96% ± 0.78 | −1.1% |
| 5 GBMs (default + tuned) + TFT | equal | 5.44% ± 1.77 | 4.55% ± 0.61 | −0.6% |
| all 7 setups incl. ARIMA, Prophet | WMAPE-optimised | 5.52% ± 2.02 | 4.77% ± 0.29 | −0.3% |

Optimised weights overfit: with only seven origins, equal weights did better.

## Selection

**Rule, fixed before the confirm origins were scored:** take the setup with the lowest tuning
WMAPE, preferring an ensemble of different model families. Result: the **equal-weight ensemble
of tuned LightGBM, tuned XGBoost and TFT**.

On the confirm origins it scored **4.71% WMAPE**, with the smallest spread of any setup (± 0.34,
against ± 1.08 for single GBMs) and almost no bias. One ensemble happened to score lower on
confirm (4.55%); switching to it would have turned confirm into a second tuning set, so the
choice stands.

### Where it still struggles (confirm origins)

| Slice | WMAPE | Bias |
| --- | ---: | ---: |
| Regular days | 4.5% | +0.4% |
| Holidays | 4.4% | +0.6% |
| **Pre-holiday days** | **12.1%** | **−8.9%** |
| Horizon weeks 1–2 | 3.0–3.1% | +1.2% |
| Horizon weeks 6–9 | 5.0–6.5% | −0.1 to −2.9% |
| Budapest_1 · Prague_3 · Prague_2 | 2.8% · 3.6% · 4.0% | |
| **Munich_1** | **10.1%** | **+5.3%** |

The pre-Christmas rush is under-forecast, and Munich's fast, uneven ramp-up is the hardest
series. Both are the obvious next steps: a dedicated pre-holiday uplift feature, and a
recency-weighted model for Munich.

## Final forecast

The selected ensemble was refitted on all history up to 2024-03-15 and forecast the 397 test
rows (`f2f forecast final r4_ensembles:ens_gbm_tft_mean`). The submission file is
`artifacts/submissions/final.csv`, and `f2f forecast submit` late-submits it to Kaggle and
stores the public and private MAPE.
