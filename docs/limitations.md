---
title: "Limitations & roadmap"
description: "What this project does not do, where it is weak, and what comes next."
---

# Limitations & roadmap

## Limitations

!!! failure "Forecast"
    - **Pre-holiday days are under-forecast.** On the confirm origins they score 11.9% WMAPE with
      −9.0% bias, against 4.4% on regular days. The Christmas rush (+50% in 2023) is the clearest
      case ([Figure 14](forecast/experiments.md#where-it-still-struggles)). Round 5's next-holiday
      and last-year-effect features did not fix it, because the run-up grows every year.
    - **Munich_1 is the hardest series** (9.6% WMAPE, +6.0% bias): a fast, uneven ramp-up with
      closed Sundays and less than three years of history. Warehouse-age and trend features,
      shorter recency and a separate young-warehouse model did not help it.
    - **Only ten origins.** Seven tuning origins make ensemble weights and hyper-parameters easy
      to overfit, and the confirm set (three origins) cannot distinguish 0.2 pp differences. The
      origin-to-origin spread (± 0.34 to ± 2.0) is larger than many of the effects reported.
    - **Seed noise is as large as most effects.** Re-training with another random seed moves
      tuning WMAPE by up to 0.3 pp. Rounds 1–4 compared single-seed runs; Round 5 uses seed means.
    - **The confirm origins have been seen.** Round 5 was selected on the tuning origins, but the
      confirm results of Round 4 were already known, so confirm is no longer a clean holdout.
    - **The Kaggle score is pending.** All accuracy figures are backtest estimates. The test
      window's holiday mix (Easter, Labour Day, 8–9 May) differs from any single backtest window,
      and the competition's top scores (3.60–3.98% MAPE) are lower than this project's estimate of
      4.6–5.5%.
    - **Explanations cover two-thirds of the forecast.** SHAP explains the four tree members
      exactly; the TFT third is reported as one *blend* term, not attributed to features. SHAP
      values are attributions of the model, not causes, and correlated features (rolling levels,
      same-weekday means) share credit somewhat arbitrarily, which is why they are shown in
      families.
    - **Intervals cannot anticipate regime shifts.** The September 2022 slowdown was covered only
      63% by the 80% interval ([Uncertainty](forecast/uncertainty.md#calibration)).

!!! failure "Optimisation"
    - **Labour costs and productivity are synthetic.** Absolute euro amounts are illustrative;
      only relative effects are meaningful ([Formulation](optim/formulation.md#assumptions)).
    - **The stochastic advantage is small** (0.2–0.4% out of sample) and not robust on actual
      demand: it won once and lost twice. Its P90 cost and service level are not better than the
      deterministic plan's.
    - **A stylised workforce:** a single repeating weekly roster, no hiring lead time, absence,
      training or shift-change costs, and what-if analysis re-plans only the deterministic model.

!!! failure "AI analyst"
    - **Small local models are unreliable.** In a real run, `qwen3:8b` mixed up a plan kind with a
      study name and gave up after two tool errors ([Examples](agent/examples.md)). The guardrails
      kept it from inventing numbers, but it did not answer. In one later run it did invent
      numbers: after querying a table in the wrong schema, it answered with made-up staffing
      assumptions. SQL errors now name the schema the table is really in, and the model retries
      with it, but a small model can still break the "every number from a tool" rule.
    - **Evaluation is narrow:** eighteen questions, no adversarial suite. The prompt gallery was
      checked on `qwen3:8b`, which still varies with small prompt changes: several candidate
      questions (yearly growth, weather effects, Sunday openings) were dropped because the model
      wrote wrong SQL for them. Explaining a forecast, it sometimes credits a whole family's effect
      to the one feature it names (*"calendar −489 from the day of the month"*, which is −141 of it).
    - **Rate limits are per process and in memory.**
    - **Conversations belong to a browser, not a person.** There are no accounts: clearing
      cookies, another browser or another device starts a new conversation, and with the default
      retention a conversation is gone after a day without activity.

## Roadmap

- [x] Rolling-origin framework with tuning and confirm origins
- [x] Five model families, ablations, Optuna tuning, ensembles
- [x] Residual-based scenarios and a two-stage staffing MILP with out-of-sample evaluation
- [x] LangGraph analyst with guardrails, React dashboard, Docker deployment
- [ ] **Score the Kaggle late submission** and add the real public and private MAPE
- [x] **Round 5 targeted fixes:** pre-holiday features (not adopted), young-warehouse features
  (adopted, though they helped Frankfurt and the autumn-2022 slowdown rather than Munich), a
  holiday-aware TFT and a seed-noise study
- [ ] **A growth-aware Christmas uplift**: scale last year's run-up by how much the run-up itself
  has grown, aimed at the −9.0% pre-holiday bias
- [ ] **Munich drivers the data lacks** (capacity, marketing, delivery area), or a hierarchical
  model that borrows the ramp-up shape of other young warehouses
- [ ] **More origins** (a denser rolling grid) to make weights and tuning less noisy, and
  conformal intervals that adapt to regime shifts
- [ ] **A richer labour model**: absence, hiring lead time, shift-change cost and a multi-week
  roster that changes over the horizon
- [ ] **Stochastic what-if** and a larger agent evaluation set, with a retry policy that feeds
  tool errors back with the valid arguments
- [ ] **Shared rate-limit state** if the app is ever scaled beyond one instance

## What would change the conclusions

If real labour data showed much cheaper overtime and temps than assumed, the stochastic plan would
add nothing. If it showed scarcer flexibility, the value of planning for uncertainty would grow,
as in the sensitivity study's tightest setting (€27k). The forecasting conclusions, in contrast, do not
depend on any synthetic input: they come from the Kaggle data and the backtests.
