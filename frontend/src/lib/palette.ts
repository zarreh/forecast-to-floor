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

export function familyColor(family: string | null | undefined): string {
  const f = (family ?? "").toLowerCase();
  return (FAMILIES as readonly string[]).includes(f) ? `var(--family-${f})` : "var(--family-other)";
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

const SERIES = ["--chart-1", "--chart-2", "--chart-3", "--chart-4", "--chart-5", "--chart-6", "--chart-7"];
export const seriesColor = (i: number): string => `var(${SERIES[i % SERIES.length]})`;

export const COST_COMPONENTS = ["roster", "overtime", "temp", "unmet"] as const;
export type CostComponent = (typeof COST_COMPONENTS)[number];
export const COST_COLOR: Record<CostComponent, string> = {
  roster: "var(--cost-roster)",
  overtime: "var(--cost-overtime)",
  temp: "var(--cost-temp)",
  unmet: "var(--cost-unmet)",
};
export const COST_LABEL: Record<CostComponent, string> = {
  roster: "Roster",
  overtime: "Overtime",
  temp: "Temps",
  unmet: "Unmet",
};
