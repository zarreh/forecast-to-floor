/** Typed fetchers for the FastAPI backend. All paths are relative, so the same build works behind the Vite
 * proxy in development and when FastAPI serves frontend/dist. */

export type Split = "tuning" | "confirm";
export type Breakdown = "warehouse" | "horizon_week" | "dow" | "day_type" | "origin" | "month";
export type PlanKind = "deterministic" | "stochastic";
export type Shift = "early" | "late" | "night";

export interface Warehouse {
  warehouse: string;
  city: string;
  country: string;
  first_date: string;
  last_date: string;
  n_days: number;
  avg_orders_last_90d: number;
}

export interface ActualRow {
  warehouse: string;
  date: string;
  orders: number;
  holiday_name: string | null;
  holiday: boolean;
  shops_closed: boolean;
}

export interface HolidayRow {
  date: string;
  name: string;
}

export interface ForecastRow {
  warehouse: string;
  date: string;
  horizon: number;
  yhat: number;
  p10: number;
  p50: number;
  p90: number;
  holiday_name: string | null;
}

/** The SHAP split of a forecast day (or a warehouse's test period), from the recent level to the forecast. */
export interface ForecastExplanation {
  title: string;
  warehouse: string;
  date: string | null;
  days: number;
  holiday: string | null;
  /** Name of the non-tree members' term, e.g. "TFT". */
  blend: string;
  /** Weight of the explained tree models in the ensemble (0 to 1). */
  tree_share: number;
  run_name: string;
  /** First and last are totals; the steps between add up from one to the other, in whole orders. */
  steps: { step: string; orders: number }[];
  /** The largest single features: value is null over a period (it varies by day). */
  drivers: { feature: string; family: string; value: string | null; orders: number }[];
  reading: string;
}

export interface LeaderboardRow {
  setup: string;
  model_type: string;
  split: Split;
  wmape_mean: number;
  wmape_std: number | null;
  wmape_worst: number | null;
  bias_mean: number | null;
  mape_mean: number | null;
  n_origins: number;
  duration_s: number | null;
}

export interface FinalRun {
  run_name: string;
  setup: string;
  cutoff: string;
  tuning_wmape: number | null;
  confirm_wmape: number | null;
  kaggle_public_mape: number | null;
  kaggle_private_mape: number | null;
  created_at: string;
  spec?: unknown;
}

export interface Plan {
  plan_id: string;
  study: string;
  kind: PlanKind;
  origin: string;
  start_date: string;
  end_date: string;
  n_scenarios: number;
  headcount: number;
  expected_cost: number;
  status: string;
  solve_seconds: number;
}

export interface PlanEvaluation {
  kind: PlanKind;
  demand_set: string;
  warehouse: string;
  n_scenarios?: number;
  roster_cost: number;
  overtime_cost: number;
  temp_cost: number;
  unmet_cost: number;
  total_cost: number;
  total_cost_p90: number | null;
  unmet_hours: number;
  idle_hours: number;
  service_level: number;
}

export interface Health {
  status: string;
  /** What the chat tells visitors: how long conversations are kept, and whether runs are traced. */
  agent?: { retention_days: number; tracing: boolean };
}

export interface Overview {
  final_run: FinalRun | null;
  best_by_family: LeaderboardRow[];
  confirm_by_family: LeaderboardRow[];
  plans: Plan[];
  plan_evaluations: PlanEvaluation[];
  warehouses: Warehouse[];
}

export interface Origin {
  origin: string;
  split: Split;
}

export interface CompareRow {
  setup: string;
  key: string | number;
  wmape: number;
  bias: number;
  n: number;
}

export interface BacktestRow {
  setup: string;
  date: string;
  y: number;
  yhat: number;
  horizon: number;
}

export interface FeatureImportanceRow {
  feature: string;
  importance: number;
}

export interface RosterRow {
  warehouse: string;
  shift: Shift;
  pattern: string;
  workers: number;
}

export interface DailyRow {
  warehouse: string;
  date: string;
  shift: Shift;
  required: number;
  rostered: number;
  overtime: number;
  temp: number;
  unmet: number;
}

export interface WhatIfRequest {
  warehouses: string[];
  demand_multiplier: number;
  minutes_per_order_multiplier: number;
  wage_multiplier: number;
  overtime_premium: number | null;
  temp_premium: number | null;
  max_overtime_hours: number | null;
  temp_capacity_multiplier: number;
}

export interface CostBreakdown {
  roster: number;
  overtime: number;
  temp: number;
  unmet: number;
  total: number;
}

export interface PlanSummary {
  costs_eur: CostBreakdown;
  headcount: number;
  headcount_by_warehouse: Record<string, number>;
  headcount_by_shift: Record<string, number>;
  hours: { required: number; rostered: number; overtime: number; temp: number; unmet: number };
  idle_hours: number;
  required_hours: number;
  status: string;
}

export interface WhatIfResult {
  request: Partial<WhatIfRequest>;
  period: [string, string];
  baseline: PlanSummary;
  scenario: PlanSummary;
  delta: {
    total_cost_eur: number;
    total_cost_pct: number | null;
    headcount: number;
    cost_per_order_baseline: number;
    cost_per_order_scenario: number;
  };
}

export interface ThreadMessage {
  id: string;
  role: "human" | "ai" | "tool" | "system";
  content: string | { type: string; text?: string }[];
  tool_calls?: { id: string; name: string; args: Record<string, unknown> }[];
  tool_call_id?: string;
  name?: string;
}

export class ApiError extends Error {
  readonly status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
    this.name = "ApiError";
  }
}

/** FastAPI's `detail` (a string or a list of validation errors) as one readable message. */
export function detailMessage(body: unknown, fallback: string): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((d) => {
          if (d && typeof d === "object" && "msg" in d) {
            const loc = "loc" in d && Array.isArray(d.loc) ? d.loc.filter((x: unknown) => x !== "body").join(".") : "";
            return loc ? `${loc}: ${String(d.msg)}` : String(d.msg);
          }
          return String(d);
        })
        .join("; ");
    }
  }
  return fallback;
}

type Params = Record<string, string | number | boolean | readonly string[] | null | undefined>;

export function buildUrl(path: string, params: Params = {}): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v === null || v === undefined) continue;
    if (Array.isArray(v)) for (const item of v) q.append(k, String(item));
    else q.append(k, String(v));
  }
  const qs = q.toString();
  return qs ? `${path}?${qs}` : path;
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, { ...init, headers: { Accept: "application/json", ...init?.headers } });
  if (!res.ok) {
    let body: unknown = null;
    try {
      body = await res.json();
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, detailMessage(body, `${res.status} ${res.statusText}`));
  }
  return (await res.json()) as T;
}

export const get = <T>(path: string, params?: Params) => request<T>(buildUrl(path, params));

export const api = {
  health: () => get<Health>("/api/health"),
  overview: () => get<Overview>("/api/overview"),
  warehouses: () => get<Warehouse[]>("/api/warehouses"),
  actuals: (p: { warehouse?: string; start?: string; end?: string } = {}) => get<ActualRow[]>("/api/actuals", p),
  holidays: (p: { warehouse?: string; start?: string; end?: string } = {}) => get<HolidayRow[]>("/api/holidays", p),
  forecast: (warehouse?: string) => get<ForecastRow[]>("/api/forecast", { warehouse }),
  explain: (warehouse: string, date?: string) => get<ForecastExplanation>("/api/forecast/explain", { warehouse, date }),
  leaderboard: (p: { split: Split; best_per_model_type?: boolean; model_type?: string; round?: string; limit?: number }) =>
    get<LeaderboardRow[]>("/api/leaderboard", p),
  origins: () => get<Origin[]>("/api/origins"),
  compare: (setups: readonly string[], breakdown: Breakdown, split: Split) =>
    get<CompareRow[]>("/api/compare", { setups, breakdown, split }),
  backtestSeries: (p: { setups: readonly string[]; origin: string; warehouse: string; split: Split }) =>
    get<BacktestRow[]>("/api/backtest-series", p),
  featureImportance: (setup: string, top = 20) => get<FeatureImportanceRow[]>("/api/feature-importance", { setup, top }),
  plans: (study = "test_period") => get<Plan[]>("/api/staffing/plans", { study }),
  evaluations: (study = "test_period", warehouse?: string) =>
    get<PlanEvaluation[]>("/api/staffing/evaluations", { study, warehouse }),
  roster: (planId: string) => get<RosterRow[]>("/api/staffing/roster", { plan_id: planId }),
  daily: (planId: string, warehouse?: string) => get<DailyRow[]>("/api/staffing/daily", { plan_id: planId, warehouse }),
  whatIf: (body: WhatIfRequest) =>
    request<WhatIfResult>("/api/staffing/what-if", {
      method: "POST",
      body: JSON.stringify(body),
      headers: { "Content-Type": "application/json" },
    }),
  thread: (id: string) => get<ThreadMessage[]>(`/api/threads/${encodeURIComponent(id)}`),
};

/** A friendly message for an API failure, by status code. */
export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.status === 429) return `Rate limit reached: ${err.message}. Please wait a moment and try again.`;
    if (err.status === 409) return err.message || "Not available yet.";
    if (err.status === 422) return `Invalid input: ${err.message}`;
    if (err.status >= 500) return "The server hit an error. Try again in a moment.";
    return err.message;
  }
  if (err instanceof TypeError) return "Can't reach the API. Is the backend running?";
  return err instanceof Error ? err.message : String(err);
}
