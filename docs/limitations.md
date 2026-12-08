---
title: "Limitations & roadmap"
description: "What this project does not do, where it is weak, and what comes next."
---

# Limitations & roadmap

## Limitations

!!! failure "Forecast"
    - **Pre-holiday days are under-forecast.** On the confirm origins they score 12.1% WMAPE with
      −8.9% bias, against 4.5% on regular days. The Christmas rush (+50% in 2023) is the clearest
      case ([Figure 14](forecast/experiments.md#where-it-still-struggles)).
    - **Munich_1 is the hardest series** (10.1% WMAPE, +5.3% bias): a fast, uneven ramp-up with
      closed Sundays and less than three years of history.
    - **Only ten origins.** Seven tuning origins make ensemble weights and hyper-parameters easy
      to overfit, and the confirm set (three origins) cannot distinguish 0.2 pp differences. The
      origin-to-origin spread (± 0.34 to ± 2.0) is larger than many of the effects reported.
    - **The Kaggle score is pending.** All accuracy figures are backtest estimates. The test
      window's holiday mix (Easter, Labour Day, 8–9 May) differs from any single backtest window,
      and the competition's top scores (3.60–3.98% MAPE) are lower than this project's estimate of
      4.7–5.9%.
    - **Intervals cannot anticipate regime shifts.** The September 2022 slowdown was covered only
      51% by the 80% interval ([Uncertainty](forecast/uncertainty.md#calibration)).

!!! failure "Optimisation"
    - **Labour costs and productivity are synthetic.** Absolute euro amounts are illustrative;
      only relative effects are meaningful ([Formulation](optim/formulation.md#assumptions)).
    - **The stochastic advantage is small** (0.2–0.3% out of sample) and not robust on actual
      demand: it won once and lost twice. Its P90 cost and service level are not better than the
      deterministic plan's.
    - **A stylised workforce:** a single repeating weekly roster, no hiring lead time, absence,
      training or shift-change costs, and what-if analysis re-plans only the deterministic model.

!!! failure "AI analyst"
    - **Small local models are unreliable.** In a real run, `qwen3:8b` mixed up a plan kind with a
      study name and gave up after two tool errors ([Examples](agent/examples.md)). The guardrails
      kept it from inventing numbers, but it did not answer.
    - **Evaluation is narrow:** eight questions, no adversarial suite.
    - **Rate limits are per process and in memory.**

## Roadmap

- [x] Rolling-origin framework with tuning and confirm origins
- [x] Five model families, ablations, Optuna tuning, ensembles
- [x] Residual-based scenarios and a two-stage staffing MILP with out-of-sample evaluation
- [x] LangGraph analyst with guardrails, React dashboard, Docker deployment
- [ ] **Score the Kaggle late submission** and add the real public and private MAPE
- [ ] **Pre-holiday uplift features** (days to the next peak, last year's peak ratio) or a dedicated
  holiday model, aimed at the −8.9% pre-holiday bias
- [ ] **A recency-weighted model for Munich**, and a check that young warehouses are not hurt by
  global training
- [ ] **More origins** (a denser rolling grid) to make weights and tuning less noisy, and
  conformal intervals that adapt to regime shifts
- [ ] **A richer labour model**: absence, hiring lead time, shift-change cost and a multi-week
  roster that changes over the horizon
- [ ] **Stochastic what-if** and a larger agent evaluation set, with a retry policy that feeds
  tool errors back with the valid arguments
- [ ] **Shared rate-limit state** if the app is ever scaled beyond one instance

## What would change the conclusions

If real labour data showed much cheaper overtime and temps than assumed, the stochastic plan would
add nothing. If it showed scarcer flexibility, the value of planning for uncertainty would grow
towards the 0.5% seen in the sensitivity study. The forecasting conclusions, in contrast, do not
depend on any synthetic input: they come from the Kaggle data and the backtests.
