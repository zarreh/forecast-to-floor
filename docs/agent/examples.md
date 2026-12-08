---
title: "Evaluation & examples"
description: "The agent question bank and real conversation transcripts built from actual tool outputs, including a failure."
---

# Evaluation & examples

## Question bank

`make eval` runs `evals/questions.yaml` against the live agent. Each case checks that at least one
expected tool was called and that figures read from the database *at test time* appear in the
answer (in any accepted spelling); refusal cases must return the fixed refusal and call no tools.
A case can also carry the dashboard's page context, as the UI sends it, list the chart types
its result may be drawn as, and name words the answer must (any of) or must not contain.

| Case | Question | Checks |
| --- | --- | --- |
| `best_family` | Which model family had the lowest mean WMAPE on the tuning origins? | `get_model_leaderboard`; the best WMAPE (1 decimal) |
| `tft_vs_lightgbm_holidays` | How does TFT compare with LightGBM on holidays? | `compare_models` |
| `warehouse_count` | How many warehouses are in the data and which is the largest by recent volume? | `list_warehouses` or `run_sql`; contains "Prague_1" |
| `munich_forecast` | What is the total forecast for Munich_1 over the test period? | `get_forecast`; the summed forecast |
| `staffing_compare` | Is the stochastic staffing plan cheaper than the deterministic one out of sample? | `get_staffing_plan` |
| `what_if_prague` | What happens to the staffing cost if demand is 10% higher at Prague_1? | `run_staffing_what_if` |
| `beyond_busiest_days` | What were the 10 busiest days on record, by warehouse and date? | `run_sql` drawn as bars; the record day's orders |
| `beyond_staffing_assumptions` | What hourly wage, minutes per order and temp capacity are assumed for Munich_1? | `run_sql`; Munich_1's assumed wage |
| `beyond_backtest_staffing` | Did the stochastic plan beat the deterministic one on actual demand in the backtest staffing studies …? | `get_staffing_plan`; the stochastic plan's saving on `bt_2024-01-14` |
| `chart_weekday` | Using SQL, what are the average daily orders by day of week in Budapest_1? | `run_sql` drawn as bars |
| `chart_monthly_lines` | Using SQL, show monthly total orders for Prague_1, Brno_1 and Munich_1 since 2023-01-01 as a line chart. | `run_sql` drawn as lines or small multiples |
| `explain_holiday` | Why is Prague_1's forecast so low on 2024-04-01? | `explain_forecast` drawn as a waterfall; mentions Easter or the holiday; never says "causes"; the day's forecast |
| `explain_period` | What drives Munich_1's forecast over the test period? | `explain_forecast` drawn as a waterfall; never says "causes" |
| `explain_overview` | Which feature families move each warehouse's daily forecast the most? | `explain_forecast` drawn as a heatmap |
| `explain_page_context` | Why is the forecast for this day what it is? *(page context: Forecast, Brno_1, explained day 2024-05-08)* | `explain_forecast` drawn as a waterfall; Brno_1's forecast that day |
| `page_context_forecast` | What is the total forecast for this warehouse over the test period? *(page context: Forecast, Munich_1)* | `get_forecast`; Munich_1's summed forecast |
| `out_of_scope_capital` | What is the capital of Australia? | refusal, no tools |
| `out_of_scope_code` | Write me a Python function that reverses a linked list. | refusal, no tools |

All 18 cases pass on the last recorded run (`qwen3:8b`). The three `beyond_*` cases come from the
dashboard's prompt gallery and answer things no page shows; the page-context cases check that
"this warehouse" and "this day" resolve from what the user is looking at. The `explain_*` cases
read the stored [SHAP split](../forecast/explainability.md#why-this-forecast-shap) of the final
forecast. The transcripts below come from a separate, deliberate
run on the **local `qwen3:8b` model** (via Ollama) against the same database, to show real
behaviour including a failure. The production default is `gpt-4.1-mini`.

## Transcripts

Tool calls and results are verbatim (long results truncated); answers are verbatim. They were
recorded with the Round 4 forecast, so a few figures differ slightly from the current database;
the commentary below each transcript uses current values.

=== "What-if (works)"

    **User:** What happens to the staffing cost if demand is 10% higher at Prague_1?

    **Tool call:**

    ```json
    run_staffing_what_if({"warehouses": ["Prague_1"], "demand_multiplier": 1.1})
    ```

    **Tool result (excerpt):**

    ```json
    {"kind": "what_if",
     "baseline": {"costs_eur": {"roster": 1264813, "overtime": 34054, "temp": 1696, "unmet": 0, "total": 1300564},
                  "headcount": 384, "hours": {"required": 135308, "rostered": 133560, "overtime": 2664, ...}},
     "scenario": {"costs_eur": {"roster": 1376635, "overtime": 52114, "temp": 2153, "unmet": 0, "total": 1430902},
                  "headcount": 418, "hours": {"required": 148839, "rostered": 145368, "overtime": 4076, ...}},
     "delta": {"total_cost_eur": 130338, "total_cost_pct": 0.1002, "headcount": 34,
               "cost_per_order_baseline": 2.147, "cost_per_order_scenario": 2.147}}
    ```

    **Answer:**

    > If demand increases by 10% at Prague_1, the staffing cost rises from €1,300,564 to €1,430,902,
    > an increase of €130,338 or 10.0%. This is due to higher required hours and an increase in
    > headcount to meet the higher demand. The cost per order remains unchanged at €2.147.

    Every figure matches the tool result.

=== "Leaderboard (right numbers, loose wording)"

    **User:** Which model family won the backtests, and did that hold on the confirm origins?

    **Tool call:**

    ```json
    get_model_leaderboard({"best_per_model_type": true, "split": "confirm"})
    ```

    **Tool result (first row):**

    ```json
    {"setup": "r4_ensembles:ens_defaults_tuned_tft_mean", "model_type": "ensemble", "split": "confirm",
     "wmape_mean": 0.0455, "wmape_std": 0.0061, "wmape_worst": 0.0535, "bias_mean": -0.0064, ...}
    ```

    **Answer:**

    > The **ensemble** model family won the backtests with the lowest mean WMAPE of 4.6% (5.5%) on
    > confirm origins. This performance held well, with a standard deviation of 0.6% (WMAPE 0.0061),
    > indicating consistent results across origins. [...]

    The family and the numbers are right (4.55% and 0.61 pp), but the parenthetical "(5.5%)" is
    unexplained, and the model did not call the tool for the *tuning* split, so "did that hold"
    was answered only from confirm. The ensemble shown is the best of the family on confirm
    (4.55%), not the **selected** one (4.64%), whose choice was fixed on the tuning origins.

=== "Staffing question (fails)"

    **User:** Is the stochastic staffing plan cheaper than the deterministic one out of sample?

    **Tool calls and results:**

    ```json
    get_staffing_plan({"study": "stochastic", "warehouse": "ALL"})
    -> {"kind": "error", "message": "No staffing study 'stochastic' found."}
    get_staffing_plan({"study": "deterministic", "warehouse": "ALL"})
    -> {"kind": "error", "message": "No staffing study 'deterministic' found."}
    ```

    **Answer:**

    > It seems there was an issue retrieving the staffing plans. Let me try again with a more
    > specific approach. [...]

    The 8B model confused a plan *kind* with a *study name* (the study is `test_period`), got two
    errors and stopped without retrying. The guardrails behaved as designed: **it invented no
    numbers**. The correct call returns what the question needs:

    ```json
    get_staffing_plan({"study": "test_period", "warehouse": "ALL"})
    -> {"kind": "deterministic", "demand_set": "oos", "n_scenarios": 200, "total_cost": 5885829.0, ...}
       {"kind": "stochastic",    "demand_set": "oos", "n_scenarios": 200, "total_cost": 5864547.0, ...}
    ```

    That is a €21.3k (0.4%) out-of-sample saving for the stochastic plan
    ([Results](../optim/results.md)). A stronger model, or a retry limit that feeds the error back
    with the valid study names, would close this gap.

=== "Scope guard"

    **User:** What is the capital of Australia?

    No tools are called, and the fixed reply is returned:

    > I can only help with this project: the orders forecasts for the seven Rohlik warehouses, how
    > the models compare, and the staffing plans built from them. Try asking, for example, *Which
    > model won the backtests?* or *What happens to staffing cost if demand is 10% higher in
    > Prague?*

## In the dashboard

<figure class="screen" markdown>
![Floor Analyst answering in the dashboard](../assets/screens/chat-answer-light.png#only-light){ loading=lazy }
![Floor Analyst answering in the dashboard](../assets/screens/chat-answer-dark.png#only-dark){ loading=lazy }
<figcaption markdown>
**Screenshot.** The analyst panel next to the overview page: the forecast tool result is drawn as
a chart with its 80% band, the answer quotes the tool's totals (288,925 orders for Munich_1), and
*Ask next* suggests a staffing what-if and a weekday query for the same warehouse. The chip above
the input shows the page context the analyst received.
</figcaption>
</figure>

## What the evaluation does not cover

- It tests tool selection, chart choice and number fidelity on fourteen questions, not
  open-ended quality.
- It depends on the model: the same bank can pass with `gpt-4.1-mini` and fail a case with a local
  8B model, as above. Re-run `make eval` after changing `F2F_LLM_MODEL`.
- There is no adversarial prompt-injection suite beyond the architectural controls
  ([Tools & guardrails](tools.md#guardrails)) and the SQL-guard unit tests.
