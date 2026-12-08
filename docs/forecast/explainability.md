---
title: "Explainability"
description: "Gain importance of the tree models, and exact SHAP explanations of every forecast day in orders."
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

## Why this forecast? (SHAP)

Gain importance describes a model on average. To answer *why is Prague_1's Easter Monday
forecast 8,828 orders?*, every day of the test-period forecast is split into additive parts, in
orders, that add up exactly to the stored forecast:

$$
\underbrace{\text{recent level}}_{10{,}135}
+ \underbrace{\text{model baseline}}_{+129}
+ \underbrace{\textstyle\sum \text{feature families}}_{-1{,}849}
+ \underbrace{\text{TFT blend}}_{+413}
= \underbrace{\text{final forecast}}_{8{,}828}
$$

For that day the model attributes −734 orders to holidays and closures (`holiday_group = easter`
alone −871, partly offset by `shops_closed = yes` at +233), −489 to the calendar (first day of
the month, early April) and −245 to Prague_1's own pattern.

<figure class="fig" markdown>
![SHAP waterfalls of two holidays](../assets/figures/shap-waterfall-light.png#only-light){ loading=lazy }
![SHAP waterfalls of two holidays](../assets/figures/shap-waterfall-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 16.** Two holidays, opposite effects. On Easter Monday Prague_1's forecast sits 1,300
orders below its recent level, mostly from the holiday group. On Liberation Day, a Wednesday with
the shops closed, the model attributes +984 orders to holidays and closures in Brno_1. It learned
that from history: Liberation Day ran 7–26% above its local median in every Czech warehouse in
2021–2023, plausibly because shut shops send shoppers online, while public holidays on average run
5% below ([holiday effects](../data/eda.md#holiday-and-event-effects)).
</figcaption>
</figure>

Across the whole test period the families move the daily forecast by different amounts per
warehouse. The recent pattern dominates in the two German warehouses, the youngest (opened
2021 and 2022) and fastest-growing, where the recent weeks say more than a short history; in the
Czech and Hungarian warehouses the calendar moves the daily forecast about as much.

<figure class="fig" markdown>
![SHAP feature families by warehouse](../assets/figures/shap-families-light.png#only-light){ loading=lazy }
![SHAP feature families by warehouse](../assets/figures/shap-families-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Figure 17.** How much each feature family moves each warehouse's daily forecast: the mean
absolute daily SHAP effect over the test period as a share of the mean daily forecast. Munich_1's
recent pattern moves its forecast by 7.8% of a day on average; user activity and the horizon
barely move any.
</figcaption>
</figure>

**How it is computed.**

1. **Exact TreeSHAP per tree member.** LightGBM (`pred_contrib`) and XGBoost (`pred_contribs`)
   compute exact Shapley values natively for the 397 test rows, categorical features included,
   so no extra library is needed. The values of each row add up to the model's raw output; the
   largest gap is below 10⁻⁶.
2. **From log space to orders, exactly.** Both tree families predict
   \(\log(\hat y / \text{level})\), so their SHAP values add up to that log ratio. With the
   logarithmic mean \(\Lambda = (\hat y - \text{level}) / \ln(\hat y / \text{level})\), each
   value \(\phi_f\) becomes \(\Lambda \phi_f\) orders: the sign is kept and the parts add up to
   \(\hat y - \text{level}\) exactly. This is the LMDI split used in index-number analysis. The
   model's expected value becomes the *model baseline*.
3. **Averaged over members.** The four tree members (two LightGBM, two XGBoost seeds) are
   averaged with their ensemble weights, a feature one member lacks counting as zero for it.
   Features are then grouped into eight families, because correlated features (the rolling
   levels, the same-weekday means) split credit between them in ways that are hard to read
   one by one.
4. **Reconciled with the ensemble.** The two TFT members (a third of the weight) are not tree
   models. The difference between the final forecast and the tree models' forecast,
   \(\tfrac13(\hat y_{\text{TFT}} - \hat y_{\text{trees}})\), is shown as one *TFT blend* term,
   explicitly not explained.

| Family | Features |
| --- | --- |
| Recent pattern | rolling levels, last day, same-weekday means, volatility, 28-day trend |
| Calendar | weekday, day of month, month, week, annual Fourier terms |
| Holidays & closures | holiday flags and group, days to/from the nearest day off, Easter and Christmas windows, next closure ahead |
| Last year | orders on the same day a year (and two years) ago, year-on-year growth |
| Trend & age | 91-day growth trend, days of history (young warehouses) |
| User activity | user-activity momentum and activity per order, at the cutoff |
| Warehouse | warehouse and country |
| Horizon | days ahead of the cutoff |

The explanations live in `forecast.final_explanation` (one row per warehouse and day) and
`forecast.final_contribution` (one row per feature, with its readable value and family).
`f2f forecast final` writes them for the models it has just fitted. `final_v2` predates them, so
`f2f forecast explain` refitted its four tree members on the same data with the same seeds; a
refit reproduces the stored backtest predictions to the order (difference 0.0 at the
2024-01-14 confirm origin), so the explanation is of the very models that made the forecast.

SHAP and gain importance answer different questions. Gain says the history and calendar families
carry most of the tuned LightGBM's splits; SHAP on the final ensemble agrees on the order but adds
direction and size per day, so a holiday's effect shows up on the day it matters instead of being
averaged away over ordinary days.

!!! warning "Attribution, not causation"
    SHAP says how *the model* arrived at a number, not how the world works. "The model attributes
    −871 orders to the Easter holiday group" is supported; "Easter lowers demand by 871 orders" is
    not. The TFT share is not explained at all, and features that move together (levels, weekday
    means) share credit somewhat arbitrarily, which is why the dashboard and the analyst talk in
    families. Explanations are computed after model selection, on the final model, and are never
    used for tuning or feature choice.
