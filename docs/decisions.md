---
title: "Decision log"
description: "The key design decisions with their rationale and the evidence behind them."
---

# Decision log

An ADR-style summary. Each row says what was decided, why, and which evidence in these docs
supports it. Status is *accepted* unless noted.

| # | Decision | Rationale | Evidence |
| ---: | --- | --- | --- |
| 1 | **Level-normalised target** (orders ÷ 14-day level at the origin) | Trees cannot extrapolate a growing series, and warehouses differ 6× in size | Raw target: 5.63% tuning but **8.65%** confirm with −7.4% bias ([Experiments](forecast/experiments.md#round-2-ablations)) |
| 2 | **Direct multi-horizon**, one global model with `horizon` as a feature | One fit serves all 61 horizons and all warehouses; no error accumulation; cheap to retrain | Global GBMs beat per-series ARIMA and Prophet by 2.6–2.8 pp on tuning |
| 3 | **Tuning vs confirm origins** (7 + 3) | Selection needs data the choice has not seen; the test period is off-limits | Tuning gain of 0.4 pp did not transfer ([Lesson 3](forecast/experiments.md#round-3-tuning)) |
| 4 | **WMAPE as the selection metric**, MAPE reported | Volume-weighted errors match what staffing needs; MAPE explodes on small days | 4.64% WMAPE vs 4.63% MAPE on confirm: same ranking ([Methodology](forecast/methodology.md#metrics)) |
| 5 | **Equal-family ensemble** of LightGBM, XGBoost and TFT (`family_mean`: a third each, split across seeds or variants) | Different error directions cancel; optimised weights overfit seven origins; seeds of one model must not count double | Round 4: confirm 4.71% ± 0.34 vs ± 1.08 for single GBMs. Round 5: tuning 5.30% → 4.90%; optimised weights worse in both rounds |
| 6 | **Selection rule fixed before confirm** (lowest tuning WMAPE, prefer mixed families; Round 5: ties within 0.1 pp, adopt only if confirm is not worse) | Prevents confirm from becoming a second tuning set | A 4.55% ensemble existed on confirm; the choice stayed. In Round 5 the gate decided between two tied candidates, which is disclosed ([Round 5](forecast/experiments.md#round-5-targeted-fixes)) |
| 6a | **Seed-averaged comparisons** (Round 5) | A different random seed moves tuning WMAPE by up to 0.3 pp | Single-seed "gains" of 0.2 pp shrank to 0.04 pp over four seeds |
| 7 | **Residual-based demand scenarios** (common + warehouse level error + bootstrapped noise) | Errors are persistent and correlated; a staffing roster must cover the whole window | 85% LOO coverage on tuning, 90% on confirm ([Uncertainty](forecast/uncertainty.md#calibration)) |
| 7a | **Explain the final forecast with native TreeSHAP, split into orders with the logarithmic mean** | Exact Shapley values from LightGBM and XGBoost themselves (no extra library); the log-mean split turns log-ratio values into orders that keep their sign and add up exactly, so a day's waterfall reconciles with the stored forecast. The TFT third is one explicit *blend* term, not a guess | Largest TreeSHAP gap below 10⁻⁶; every day adds up to within 10⁻¹¹ orders; a refit reproduces the stored predictions exactly ([Explainability](forecast/explainability.md#why-this-forecast-shap)) |
| 8 | **Two-stage stochastic MILP** (roster now, recourse per scenario) with deterministic as baseline | Rosters are commitments, overtime and temps are recourse; VSS quantifies what uncertainty is worth | 0.2–0.4% VSS out of sample; highest (€27k) with no overtime and half the temps ([Results](optim/results.md)) |
| 9 | **Out-of-sample evaluation** (200 fresh scenarios + actuals for backtests) | In-sample objective values flatter the stochastic plan | Stochastic won once and lost twice on actuals |
| 10 | **Synthetic labour parameters, documented and seeded** | Real data is not public; the method must still be runnable | `configs/optim.yaml`, seed 7 ([Formulation](optim/formulation.md#assumptions)) |
| 11 | **Postgres for everything** (results, agent threads) | One system to run and seed; relational results; one source of truth for API, agent and figures | [Data platform](engineering/data-platform.md) |
| 12 | **AG-UI over SSE** for the agent stream | A typed event protocol with tool-call events lets the UI render tool results as charts | [AI analyst](agent/index.md) |
| 13 | **Typed tools first, guarded SQL last** | Specific tools return the right slice with totals; SQL is the escape hatch | [Tools & guardrails](agent/tools.md) |
| 14 | **Scope guard before the agent** | A public endpoint must not be a free general-purpose LLM | Off-topic questions use no tools ([Examples](agent/examples.md)) |
| 15 | **Self-contained docs** (vendored Mermaid, KaTeX, Inter) | CDNs fail behind corporate proxies; a portfolio site must render everywhere | [Deployment](engineering/deployment.md#this-documentation-site) |
| 16 | **Seed-based deployment**, nothing trained on the server | A small image, no training libraries in production, reproducible state | [Deployment](engineering/deployment.md) |

## Decisions that were reversed or refined

- **Prophet yearly seasonality off below 400 days of history.** A first run scored 15% and
  produced +477% in a Munich window.
- **TFT with a one-year look-back was dropped.** It did not finish within budget on a shared 8 GB
  GPU; in Round 5, with the GPU to itself, it finished but scored worse (6.00% against 5.83%), so
  the 182-day look-back stayed.
- **Pre-holiday features were not adopted** (Round 5). Over four seeds they gained 0.04 pp and did
  not reduce the Christmas Eve bias.
- **The Round 4 ensemble was replaced** by the Round 5 one, with better tuning WMAPE (4.90% against
  5.30%) and a confirm score that is not worse (4.64% against 4.71%).
- **Optimised ensemble weights were rejected** after leave-one-origin-out showed no gain over
  equal weights.
- **Single tuned models were not selected**, because the tuning gain did not hold on confirm.
