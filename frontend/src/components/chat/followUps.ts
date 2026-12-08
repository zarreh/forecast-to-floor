/** Suggested next questions after an answer, from the tools it used. Pure, so tested; every suggestion is a prompt
 * from the checked library, with the warehouse swapped in where the answer was about one. */

import { promptById } from "./prompts";

export interface CallInfo {
  toolName: string;
  args?: unknown;
}

const WAREHOUSE = /\b[A-Z][a-z]+_\d\b/;

const warehouseOf = (args: unknown): string | undefined => {
  if (!args || typeof args !== "object") return undefined;
  const a = args as Record<string, unknown>;
  if (typeof a.warehouse === "string" && WAREHOUSE.test(a.warehouse)) return a.warehouse;
  if (Array.isArray(a.warehouses) && a.warehouses.length === 1 && typeof a.warehouses[0] === "string") return a.warehouses[0];
  return undefined;
};

/** A library prompt's text, with its warehouse replaced by `warehouse` when given. */
export function promptText(id: string, warehouse?: string): string | undefined {
  const text = promptById(id)?.text;
  return text && warehouse ? text.replace(WAREHOUSE, warehouse) : text;
}

const NEXT: Record<string, (wh: string | undefined) => (string | undefined)[]> = {
  get_forecast: (wh) => (wh ? [promptText("s_whatif", wh), promptText("d_weekday", wh)] : [promptText("f_munich"), promptText("s_compare")]),
  get_actual_orders: (wh) => [promptText("f_munich", wh), promptText("d_weekday", wh)],
  list_warehouses: () => [promptText("d_busiest"), promptText("d_blackout")],
  get_model_leaderboard: () => [promptText("m_holidays"), promptText("m_rounds")],
  compare_models: () => [promptText("m_features"), promptText("m_winner")],
  get_backtest_series: () => [promptText("m_holidays"), promptText("m_winner")],
  get_feature_importance: () => [promptText("f_families"), promptText("m_winner")],
  explain_forecast: (wh) => [promptText("f_drivers", wh), promptText("f_families")],
  get_staffing_plan: () => [promptText("s_backtests"), promptText("s_whatif")],
  get_roster: (wh) => [promptText("s_whatif", wh), promptText("s_assumptions", wh)],
  run_staffing_what_if: (wh) => [promptText("s_compare"), promptText("s_assumptions", wh)],
  run_sql: () => [promptText("d_busiest"), promptText("m_rounds")],
  describe_tables: () => [promptText("d_busiest"), promptText("m_rounds")],
};

/** Up to `n` follow-ups, the latest tool's first, never repeating the question just asked. */
export function followUps(calls: readonly CallInfo[], asked: string, n = 3): string[] {
  const out: string[] = [];
  const norm = (s: string) => s.trim().toLowerCase();
  for (const call of [...calls].reverse()) {
    for (const q of NEXT[call.toolName]?.(warehouseOf(call.args)) ?? []) {
      if (q && norm(q) !== norm(asked) && !out.includes(q)) out.push(q);
    }
  }
  return out.slice(0, n);
}
