/** Ready-to-run questions for the Floor Analyst: the single source for the chat welcome, the Ask AI gallery and the
 * Overview hero. Each was checked against the live agent (local qwen3:8b) and against SQL before it was added. */

import { BrainCircuitIcon, DatabaseIcon, type LucideIcon, TrendingUpIcon, UsersIcon } from "lucide-react";

import type { Route } from "@/lib/router";

export type PromptCategory = "data" | "forecast" | "models" | "staffing";
export type PromptOutput = "chart" | "table" | "what-if" | "text";

export interface Prompt {
  id: string;
  text: string;
  category: PromptCategory;
  /** Answers something no dashboard page shows. */
  beyond: boolean;
  /** How the agent gets the answer, shown in the gallery. */
  how: string;
  output: PromptOutput;
}

export const CATEGORIES: Record<PromptCategory, { label: string; Icon: LucideIcon; route: Route }> = {
  data: { label: "Data", Icon: DatabaseIcon, route: "/data" },
  forecast: { label: "Forecast", Icon: TrendingUpIcon, route: "/forecast" },
  models: { label: "Models", Icon: BrainCircuitIcon, route: "/models" },
  staffing: { label: "Staffing", Icon: UsersIcon, route: "/staffing" },
};

export const CATEGORY_ORDER: readonly PromptCategory[] = ["forecast", "models", "staffing", "data"];

export const PROMPTS: readonly Prompt[] = [
  // Forecast
  { id: "f_munich", category: "forecast", beyond: false, output: "chart", text: "What does the forecast look like for Munich_1?", how: "Reads the final forecast with its 80% band" },
  { id: "f_highest", category: "forecast", beyond: false, output: "chart", text: "Which warehouse has the highest forecast in the test period?", how: "Bars of the forecast total per warehouse" },
  { id: "f_why_day", category: "forecast", beyond: false, output: "chart", text: "Why is Prague_1's forecast so low on 2024-04-01?", how: "SHAP split of one forecast day, as a waterfall" },
  { id: "f_drivers", category: "forecast", beyond: true, output: "chart", text: "What drives Munich_1's forecast over the test period?", how: "SHAP over the whole test period, as a waterfall" },
  { id: "f_families", category: "forecast", beyond: true, output: "chart", text: "Which feature families move each warehouse's daily forecast the most?", how: "SHAP by feature family and warehouse, as a heatmap" },
  // Models
  { id: "m_winner", category: "models", beyond: false, output: "chart", text: "Which model family won the backtests?", how: "WMAPE bars from the backtest leaderboard" },
  { id: "m_holidays", category: "models", beyond: false, output: "chart", text: "How do LightGBM and TFT compare on holidays?", how: "Breaks WMAPE down by day type" },
  { id: "m_rounds", category: "models", beyond: true, output: "chart", text: "Using SQL on forecast.backtest_run with split = 'tuning', show the best WMAPE in each experiment round.", how: "SQL over every experiment, as WMAPE bars" },
  { id: "m_runtime", category: "models", beyond: true, output: "chart", text: "Using SQL, what is the average backtest run time per model family?", how: "SQL over the run times, as bars" },
  { id: "m_features", category: "models", beyond: false, output: "chart", text: "Which features matter most to the LightGBM model?", how: "Reads gain-based feature importance" },
  // Staffing
  { id: "s_compare", category: "staffing", beyond: false, output: "chart", text: "Is the stochastic staffing plan cheaper than the deterministic one?", how: "Reads both plans' out-of-sample costs" },
  { id: "s_whatif", category: "staffing", beyond: false, output: "what-if", text: "What happens to staffing cost if demand is 10% higher at Prague_1?", how: "Re-solves the staffing MILP live" },
  { id: "s_roster", category: "staffing", beyond: false, output: "chart", text: "Show the stochastic roster for Prague_1 and explain its weekly pattern.", how: "A heatmap of days off by shift" },
  { id: "s_backtests", category: "staffing", beyond: true, output: "table", text: "Did the stochastic plan beat the deterministic one on actual demand in the backtest staffing studies bt_2023-03-15, bt_2023-11-15 and bt_2024-01-14?", how: "Reads the backtest staffing studies" },
  { id: "s_assumptions", category: "staffing", beyond: true, output: "table", text: "Using SQL on optim.warehouse_params, what hourly wage, minutes per order and temp capacity are assumed for Munich_1?", how: "SQL on the synthetic staffing assumptions" },
  { id: "s_solver", category: "staffing", beyond: true, output: "chart", text: "Using SQL, chart how long the solver took for each staffing plan.", how: "SQL on the solver log, as bars" },
  // Data
  { id: "d_busiest", category: "data", beyond: true, output: "chart", text: "What were the 10 busiest days on record, by warehouse and date?", how: "SQL ranking every observed day" },
  { id: "d_weekday", category: "data", beyond: true, output: "chart", text: "Using SQL, what are the average daily orders by day of week in Budapest_1?", how: "SQL grouping orders by weekday" },
  { id: "d_years", category: "data", beyond: true, output: "chart", text: "Using SQL, compare each warehouse's total orders in 2022 and 2023.", how: "SQL yearly totals, as grouped bars" },
  { id: "d_monthly", category: "data", beyond: true, output: "chart", text: "Using SQL, show monthly total orders for Prague_1, Brno_1 and Munich_1 since 2023-01-01 as a line chart.", how: "SQL monthly totals, one line per warehouse" },
  { id: "d_snow", category: "data", beyond: true, output: "chart", text: "Using SQL, plot Prague_1 daily orders against snowfall as a scatter.", how: "SQL joining orders with the weather, as a scatter" },
  { id: "d_heatmap", category: "data", beyond: true, output: "chart", text: "Using SQL, show average daily orders by warehouse and ISO weekday as a heatmap.", how: "SQL by warehouse and weekday, as a heatmap" },
  { id: "d_blackout", category: "data", beyond: true, output: "table", text: "How many orders did each warehouse get on blackout or mini-shutdown days?", how: "SQL on the calendar's disruption flags" },
  { id: "d_trend", category: "data", beyond: false, output: "chart", text: "Show daily orders in Prague_1 over the last 90 days. How have they trended?", how: "Reads order history with holidays marked" },
];

export const promptById = (id: string): Prompt | undefined => PROMPTS.find((p) => p.id === id);

const ROUTE_CATEGORY: Partial<Record<Route, PromptCategory>> = {
  "/forecast": "forecast",
  "/models": "models",
  "/staffing": "staffing",
  "/data": "data",
};

/** Starter prompts for a page: on a section page, its category first, then one prompt from each other category
 * (beyond-dashboard ones first); elsewhere a mix across categories in listing order, basics first. */
export function promptsFor(route: Route, n = 5): Prompt[] {
  const home = ROUTE_CATEGORY[route];
  const inOrder = (c: PromptCategory) => PROMPTS.filter((p) => p.category === c);
  const ranked = (c: PromptCategory) => (home ? [...inOrder(c)].sort((a, b) => Number(b.beyond) - Number(a.beyond)) : inOrder(c));
  const out: Prompt[] = home ? ranked(home).slice(0, 3) : [];
  // Round-robin over the other categories, so every area is represented.
  const queues = CATEGORY_ORDER.filter((c) => c !== home).map(ranked);
  while (out.length < n && queues.some((q) => q.length)) {
    for (const q of queues) {
      const next = q.shift();
      if (next && out.length < n) out.push(next);
    }
  }
  return out;
}
