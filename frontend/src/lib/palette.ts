/** Shared chart colours. Values are CSS variables, so they follow the theme without re-rendering. */

export const FAMILIES = ["lightgbm", "xgboost", "tft", "arima", "prophet", "ensemble"] as const;
export type Family = (typeof FAMILIES)[number];

export const FAMILY_LABEL: Record<string, string> = {
  lightgbm: "LightGBM",
  xgboost: "XGBoost",
  tft: "TFT",
  arima: "ARIMA",
  prophet: "Prophet",
  ensemble: "Ensemble",
};

/** One stable colour per model family, taken from the shared --chart-N ramp so it follows the theme. The ensemble is
 * the primary red (the forecast); --chart-3 stays free for holiday marks. */
export const FAMILY_COLOR: Record<Family, string> = {
  lightgbm: "var(--chart-4)",
  xgboost: "var(--chart-8)",
  tft: "var(--chart-5)",
  arima: "var(--chart-6)",
  prophet: "var(--chart-2)",
  ensemble: "var(--chart-1)",
};
export const OTHER_COLOR = "var(--chart-muted)";

export function familyColor(family: string | null | undefined): string {
  const f = (family ?? "").toLowerCase();
  return (FAMILIES as readonly string[]).includes(f) ? FAMILY_COLOR[f as Family] : OTHER_COLOR;
}

export function familyLabel(family: string | null | undefined): string {
  const f = (family ?? "").toLowerCase();
  return FAMILY_LABEL[f] ?? (family || "Other");
}

/** Guess the family of a 'round:setup' label from its text (used where only labels are known). */
export function familyOf(setup: string, known?: ReadonlyMap<string, string>): string {
  const hit = known?.get(setup);
  if (hit) return hit;
  const s = setup.toLowerCase();
  if (s.includes("ensemble") || s.includes("blend")) return "ensemble";
  return FAMILIES.find((f) => s.includes(f)) ?? (s.includes("lgbm") ? "lightgbm" : s.includes("xgb") ? "xgboost" : "other");
}

/** Categorical series (e.g. warehouses); skips --chart-3, which means "holiday". */
const SERIES = ["--chart-1", "--chart-2", "--chart-4", "--chart-5", "--chart-6", "--chart-8", "--chart-presentation"];
export const seriesColor = (i: number): string => `var(${SERIES[i % SERIES.length]})`;

export const COST_COMPONENTS = ["roster", "overtime", "temp", "unmet"] as const;
export type CostComponent = (typeof COST_COMPONENTS)[number];
export const COST_COLOR: Record<CostComponent, string> = {
  roster: "var(--chart-2)",
  overtime: "var(--chart-8)",
  temp: "var(--chart-4)",
  unmet: "var(--chart-1)",
};
export const COST_LABEL: Record<CostComponent, string> = {
  roster: "Roster",
  overtime: "Overtime",
  temp: "Temps",
  unmet: "Unmet",
};
