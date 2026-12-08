---
title: "Forecasting"
description: "Overview of the forecasting work: design, models, experiments and the final ensemble."
---

# Forecasting

The goal is a daily orders forecast for the next 61 days per warehouse that is *honestly*
evaluated and that carries a calibrated uncertainty. Everything is built around one rule: **the
test period is never used for tuning or model selection.** Decisions are made on rolling-origin
backtests over the training period, and a second set of held-back origins checks the decisions.

```mermaid
flowchart TB
    subgraph EVAL["Evaluate"]
        direction LR
        P["Panel<br/>orders + calendar"] --> O["Origins<br/>7 tuning · 3 confirm"] --> X["Context<br/>cut at origin"] --> M["5 model<br/>families"] --> S[("Scores<br/>Postgres · MLflow")]
    end
    subgraph SELECT["Select and finalise"]
        direction LR
        EN["Ensemble<br/>leave-one-origin-out"] --> SEL{"Selection rule<br/>fixed before confirm"} --> FIN["Final refit<br/>to 2024-03-15"] --> UNC["Error model<br/>P10-P90 · scenarios"]
    end
    EVAL --> SELECT
```

## The result in one table

| Stage | Setup | Tuning WMAPE | Confirm WMAPE |
| --- | --- | ---: | ---: |
| Reference | Same-weekday naive (all 10 origins) | 7.1% | |
| Round 1 | LightGBM, default | 5.88% ± 2.01 | 4.73% ± 1.08 |
| Round 3 | LightGBM, Optuna-tuned | 5.50% ± 1.58 | 4.84% ± 1.03 |
| Round 4 | LightGBM-tuned + XGBoost-tuned + TFT, equal weights | 5.30% ± 1.66 | 4.71% ± 0.34 |
| Round 5 | **LightGBM + XGBoost with trend features (2 seeds each) + two TFTs, a third per family** | **4.90% ± 1.19** | **4.64% ± 0.57** |

The final ensemble's Kaggle-style MAPE is 4.63% on the confirm origins and 5.47% on the tuning
origins. Round 5 was chosen after the confirm results of Round 4 were known, so its confirm score is
a sanity check rather than a clean holdout ([Round 5](experiments.md#round-5-targeted-fixes)).
The real test score is still pending (a Kaggle late submission), so treat these as estimates.

## In this section

<div class="grid cards" markdown>

-   :material-flask-outline: **[Methodology](methodology.md)**

    Rolling origins, tuning vs confirm, leakage protection and the metric definitions.

-   :material-table-column: **[Features](features.md)**

    Direct multi-horizon rows, the level-normalised target and seven feature groups.

-   :material-brain: **[Models](models.md)**

    Why each family, how it is configured and where it fails.

-   :material-chart-bar: **[Experiments & results](experiments.md)**

    Five rounds with figures, lessons learned and the selection rules.

-   :material-magnify: **[Explainability](explainability.md)**

    What the models use on average (gain), and why each forecast day is what it is (SHAP).

-   :material-chart-bell-curve: **[Uncertainty](uncertainty.md)**

    A residual error model, calibration and demand scenarios.

-   :material-flag-checkered: **[Final forecast](final-forecast.md)**

    The test-period forecast for all seven warehouses with its 80% interval.

</div>
