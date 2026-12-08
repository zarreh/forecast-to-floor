/** Map a tool result (the JSON string a tool returned) to a visual the chat can render. Pure, so it's unit-tested. */

import type { PlanEvaluation, Plan, WhatIfResult } from "@/lib/api";
import { humanize, splitSetup } from "@/lib/format";

import { type ChartSpec, chartSpec } from "./queryChart";

export type Row = Record<string, string | number | boolean | null>;

export interface VisualSeries {
  key: string;
  label: string;
}

export type Visual =
  | { type: "table"; title: string; rows: Row[]; columns: string[]; total: number; note?: string }
  /** A table result with a chart spec: the chart, then its rows (and the SQL behind an ad-hoc query). */
  | { type: "query"; title: string; chart: ChartSpec; rows: Row[]; columns: string[]; total: number; note?: string; sql?: string }
  | {
      type: "line";
      title: string;
      subtitle?: string;
      rows: Row[];
      x: string;
      series: VisualSeries[];
      band?: { lo: string; hi: string };
      holidayKey?: string;
      /** Warehouse the series belongs to, when known: lets the chart look up its holidays. */
      warehouse?: string;
      /** The first series is observed data (drawn solid, neutral colour). */
      actualFirst?: boolean;
    }
  | {
      type: "bars";
      title: string;
      subtitle?: string;
      rows: Row[];
      category: string;
      series: VisualSeries[];
      horizontal: boolean;
      format: "pct" | "number";
    }
  | { type: "staffing"; title: string; evaluations: PlanEvaluation[]; plans: Plan[] }
  | { type: "what_if"; title: string; result: WhatIfResult }
  | { type: "error"; title: string; message: string };

/** Friendly step labels for the tool timeline. */
export const TOOL_LABELS: Record<string, string> = {
  list_warehouses: "Listing the warehouses",
  get_actual_orders: "Reading order history",
  get_forecast: "Reading the forecast",
  get_model_leaderboard: "Reading the leaderboard",
  compare_models: "Comparing models",
  get_backtest_series: "Pulling a backtest window",
  get_feature_importance: "Reading feature importance",
  explain_forecast: "Explaining the forecast",
  get_staffing_plan: "Reading the staffing plans",
  get_roster: "Reading the roster",
  run_staffing_what_if: "Running a what-if re-plan",
  describe_tables: "Reading the database schema",
  run_sql: "Querying the database",
};

export const toolLabel = (name: string): string => TOOL_LABELS[name] ?? humanize(name);

type Payload = Record<string, unknown> & { kind?: unknown };

export function parsePayload(result: unknown): Payload | null {
  let value = result;
  if (typeof value === "string") {
    try {
      value = JSON.parse(value);
    } catch {
      return null;
    }
  }
  if (Array.isArray(value)) {
    // MCP-style content parts: [{type:'text', text:'{...}'}]
    const text = value.find((p): p is { text: string } => !!p && typeof p === "object" && typeof (p as { text?: unknown }).text === "string");
    return text ? parsePayload(text.text) : null;
  }
  return value && typeof value === "object" ? (value as Payload) : null;
}

const rowsOf = (p: Payload): Row[] => (Array.isArray(p.rows) ? (p.rows as Row[]) : []);
const str = (v: unknown): string | undefined => (typeof v === "string" && v ? v : undefined);
const strList = (v: unknown): string[] => (Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : typeof v === "string" ? [v] : []);

export function columnsOf(rows: readonly Row[]): string[] {
  const cols: string[] = [];
  for (const r of rows.slice(0, 20)) for (const k of Object.keys(r)) if (!cols.includes(k)) cols.push(k);
  return cols;
}

/** Long rows → wide rows: one row per `index` value, one column per `column` value. Keeps first-seen order. */
export function pivot(rows: readonly object[], index: string, column: string, value: string): { rows: Row[]; columns: string[] } {
  const byKey = new Map<string, Row>();
  const columns: string[] = [];
  for (const obj of rows) {
    const r = obj as Row;
    const k = String(r[index]);
    const c = String(r[column]);
    if (!columns.includes(c)) columns.push(c);
    let out = byKey.get(k);
    if (!out) {
      out = { [index]: r[index] ?? null };
      byKey.set(k, out);
    }
    out[c] = r[value] ?? null;
  }
  return { rows: [...byKey.values()], columns };
}

/** Short series names for 'round:setup' labels, falling back to the full label if names collide. */
export function setupLabels(setups: readonly string[]): Record<string, string> {
  const names = setups.map((s) => splitSetup(s).name);
  const dup = names.some((n, i) => names.indexOf(n) !== i);
  return Object.fromEntries(setups.map((s, i) => [s, dup ? s : (names[i] ?? s)]));
}

function titleFor(tool: string, p: Payload): string {
  const wh = str(p.warehouse);
  switch (tool) {
    case "list_warehouses":
      return "Warehouses";
    case "get_actual_orders":
      return wh ? `Daily orders · ${wh}` : "Daily orders";
    case "get_forecast":
      return wh ? `Forecast · ${wh}` : "Forecast totals by warehouse";
    case "get_model_leaderboard":
      return "Backtest leaderboard";
    case "compare_models":
      return `WMAPE by ${humanize(str(p.breakdown) ?? "breakdown").toLowerCase()}`;
    case "get_backtest_series":
      return "Backtest window: forecast vs actual";
    case "get_feature_importance":
      return "Feature importance";
    case "get_staffing_plan":
      return "Staffing plans";
    case "get_roster":
      return "Roster";
    case "run_staffing_what_if":
      return "What-if re-plan";
    case "run_sql":
      return "Query result";
    default:
      return humanize(tool);
  }
}

export function toVisual(toolName: string, result: unknown, args?: unknown): Visual | null {
  const p = parsePayload(result);
  if (!p) return null;
  const title = titleFor(toolName, p);
  const rows = rowsOf(p);
  switch (p.kind) {
    case "error":
      return { type: "error", title, message: str(p.message) ?? "The tool returned an error." };
    case "schema":
      return null;
    case "table": {
      if (!rows.length) return { type: "table", title, rows: [], columns: [], total: 0, note: str(p.note) };
      const total = typeof p.n_rows === "number" ? p.n_rows : rows.length;
      const chart = chartSpec(p.chart, rows);
      const named = str(p.title) ?? title;
      if (chart) return { type: "query", title: named, chart, rows, columns: columnsOf(rows), total, note: str(p.note), sql: str(p.sql) };
      return { type: "table", title: named, rows, columns: columnsOf(rows), total, note: str(p.note) };
    }
    case "timeseries": {
      const x = str(p.x) ?? "date";
      const ys = strList(p.y);
      const keys = ys.length ? ys : ["orders"];
      return {
        type: "line",
        title,
        rows,
        x,
        series: keys.map((k) => ({ key: k, label: humanize(k) })),
        holidayKey: rows.some((r) => r.holiday_name) ? "holiday_name" : undefined,
        warehouse: str(p.warehouse),
        actualFirst: true,
      };
    }
    case "forecast": {
      const x = str(p.x) ?? "date";
      const ys = strList(p.y);
      const band = strList(p.band);
      const model = str(p.model);
      return {
        type: "line",
        title,
        subtitle: model ? `Model ${model}` : undefined,
        rows,
        x,
        series: (ys.length ? ys : ["yhat"]).map((k) => ({ key: k, label: k === "yhat" ? "Forecast" : humanize(k) })),
        band: band.length === 2 ? { lo: band[0] as string, hi: band[1] as string } : undefined,
        holidayKey: rows.some((r) => r.holiday_name) ? "holiday_name" : undefined,
        warehouse: str(p.warehouse),
      };
    }
    case "backtest": {
      const x = str(p.x) ?? "date";
      const y = str(p.y) ?? "yhat";
      const actual = str(p.actual) ?? "y";
      const seriesKey = str(p.series) ?? "setup";
      const wide = pivot(rows, x, seriesKey, y);
      const actualByX = new Map(rows.map((r) => [String(r[x]), r[actual] ?? null]));
      const labels = setupLabels(wide.columns);
      return {
        type: "line",
        title,
        rows: wide.rows.map((r) => ({ ...r, __actual: actualByX.get(String(r[x])) ?? null })),
        x,
        series: [{ key: "__actual", label: "Actual" }, ...wide.columns.map((c) => ({ key: c, label: labels[c] ?? c }))],
        warehouse: args && typeof args === "object" ? str((args as Record<string, unknown>).warehouse) : undefined,
        actualFirst: true,
      };
    }
    case "grouped_bar": {
      const x = str(p.x) ?? "key";
      const y = str(p.y) ?? "wmape";
      const seriesKey = str(p.series) ?? "setup";
      const wide = pivot(rows, x, seriesKey, y);
      const labels = setupLabels(wide.columns);
      return {
        type: "bars",
        title,
        subtitle: str(p.breakdown) ? `${humanize(y)} by ${humanize(str(p.breakdown) as string).toLowerCase()}` : undefined,
        rows: wide.rows,
        category: x,
        series: wide.columns.map((c) => ({ key: c, label: labels[c] ?? c })),
        horizontal: false,
        format: /wmape|mape|bias|pct|share/.test(y) ? "pct" : "number",
      };
    }
    case "bar": {
      const x = str(p.x) ?? "feature";
      const y = str(p.y) ?? "importance";
      return {
        type: "bars",
        title,
        rows,
        category: x,
        series: [{ key: y, label: humanize(y) }],
        horizontal: true,
        format: y === "importance" || /wmape|pct|share/.test(y) ? "pct" : "number",
      };
    }
    case "staffing":
      return {
        type: "staffing",
        title,
        evaluations: rows as unknown as PlanEvaluation[],
        plans: (Array.isArray(p.plans) ? p.plans : []) as Plan[],
      };
    case "what_if":
      if (!p.baseline || !p.scenario || !p.delta) return null;
      return { type: "what_if", title, result: p as unknown as WhatIfResult };
    default:
      return rows.length ? { type: "table", title, rows, columns: columnsOf(rows), total: rows.length } : null;
  }
}
