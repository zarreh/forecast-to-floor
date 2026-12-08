---
title: "Explainability"
description: "What the tuned LightGBM uses, by feature and by feature family."
---

# Explainability

The tree models expose **gain importance**: the share of total loss reduction each feature
contributes, normalised to sum to 1. It is stored per run in `forecast.feature_importance`, served
by the API and available to the agent (`get_feature_importance`).

<figure class="fig" markdown>
![Feature importance of the tuned LightGBM](../assets/figures/feature-importance-light.png#only-light){ loading=lazy }
![Feature importance of the tuned LightGBM](../assets/figures/feature-importance-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 15.** Left: the 20 most important of 43 features of `r3_tuned_lightgbm:lightgbm_tuned`,
coloured by family. Right: importance summed by family.
</figcaption>
</figure>

## Reading the chart

- **Recent level and weekday pattern lead.** `sdow4_ratio` (the same-weekday mean of the last four
  weeks relative to the level) is the single most important feature at 8.4%; the history family
  carries 23% in total.
- **Calendar features dominate in sum (46%)**, but that family has 11 columns: `month`, `dow`,
  `week_of_year` and the annual Fourier terms jointly encode the seasonal shape.
- **Last year's orders matter.** The year-on-year family (10%) lets the model reproduce the shape
  of a season it saw a year ago, and removing it raises WMAPE by 0.17 pp with a much worse worst
  origin ([Experiments](experiments.md#round-2-ablations)).
- **The horizon is a real input** (3%): the model learns how much to trust recent level versus
  seasonal shape as the target date moves away.

!!! warning "Gain importance is not marginal value"
    The holiday family has only 8% of the gain, yet removing it is the most damaging ablation
    (+0.28 pp), because holidays are rare, high-leverage days and gain is dominated by the many
    ordinary days. Use importance to understand *what the model looks at* and ablations to decide
    *what to keep*.
