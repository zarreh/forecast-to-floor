/** Number and date formatters shared by pages, charts and chat visuals. */

const nf = (opts: Intl.NumberFormatOptions) => new Intl.NumberFormat("en-US", opts);

const INT = nf({ maximumFractionDigits: 0 });
const COMPACT = nf({ notation: "compact", maximumFractionDigits: 1 });
const EUR = nf({ style: "currency", currency: "EUR", maximumFractionDigits: 0 });
const EUR_COMPACT = nf({ style: "currency", currency: "EUR", notation: "compact", maximumFractionDigits: 1 });
const EUR_CENTS = nf({ style: "currency", currency: "EUR", minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const DASH = "–";

const ok = (v: number | null | undefined): v is number => typeof v === "number" && Number.isFinite(v);

/** A share (0.0538) as a percentage ("5.38%"). */
export function pct(v: number | null | undefined, digits = 2): string {
  return ok(v) ? `${(v * 100).toFixed(digits)}%` : DASH;
}

/** A signed share as a percentage with an explicit sign ("+1.2%", "−0.9%"). */
export function signedPct(v: number | null | undefined, digits = 1): string {
  if (!ok(v)) return DASH;
  const s = Math.abs(v * 100).toFixed(digits);
  if (Number(s) === 0) return `${(0).toFixed(digits)}%`;
  return `${v > 0 ? "+" : "−"}${s}%`;
}

/** Axis ticks for shares: "4%", "3.5%" (no trailing ".0"). */
export function pctAxis(v: number): string {
  return ok(v) ? `${Number((v * 100).toFixed(1))}%` : "";
}

export function int(v: number | null | undefined): string {
  return ok(v) ? INT.format(Math.round(v)) : DASH;
}

export function signedInt(v: number | null | undefined): string {
  if (!ok(v)) return DASH;
  const r = Math.round(v);
  return r > 0 ? `+${INT.format(r)}` : r < 0 ? `−${INT.format(-r)}` : "0";
}

export function compact(v: number | null | undefined): string {
  return ok(v) ? COMPACT.format(v) : DASH;
}

export function eur(v: number | null | undefined, opts: { compact?: boolean; cents?: boolean } = {}): string {
  if (!ok(v)) return DASH;
  if (opts.cents) return EUR_CENTS.format(v);
  return (opts.compact ? EUR_COMPACT : EUR).format(v);
}

export function signedEur(v: number | null | undefined, opts: { compact?: boolean } = {}): string {
  if (!ok(v)) return DASH;
  const body = eur(Math.abs(v), opts);
  return v > 0 ? `+${body}` : v < 0 ? `−${body}` : body;
}

export function hours(v: number | null | undefined): string {
  return ok(v) ? `${INT.format(Math.round(v))} h` : DASH;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const DOW = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

function parts(iso: string): [number, number, number] | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  return m ? [Number(m[1]), Number(m[2]), Number(m[3])] : null;
}

/** "2024-03-15" → "Mar 15, 2024" (or "Mar 15" with short). Parsed as a calendar date, no time zone shift. */
export function date(iso: string | null | undefined, style: "short" | "long" | "month" = "long"): string {
  if (!iso) return DASH;
  const p = parts(iso);
  if (!p) return iso;
  const [y, m, d] = p;
  const mon = MONTHS[m - 1] ?? "";
  if (style === "short") return `${mon} ${d}`;
  if (style === "month") return `${mon} ${y}`;
  return `${mon} ${d}, ${y}`;
}

export function weekday(iso: string): string {
  const p = parts(iso);
  if (!p) return "";
  const [y, m, d] = p;
  return DOW[new Date(Date.UTC(y, m - 1, d)).getUTCDay()] ?? "";
}

/** ISO date of the Monday starting the week that contains `iso`. */
export function weekStart(iso: string): string {
  const p = parts(iso);
  if (!p) return iso;
  const [y, m, d] = p;
  const t = new Date(Date.UTC(y, m - 1, d));
  const shift = (t.getUTCDay() + 6) % 7;
  t.setUTCDate(t.getUTCDate() - shift);
  return t.toISOString().slice(0, 10);
}

export function addDays(iso: string, days: number): string {
  const p = parts(iso);
  if (!p) return iso;
  const [y, m, d] = p;
  const t = new Date(Date.UTC(y, m - 1, d + days));
  return t.toISOString().slice(0, 10);
}

/** "r3_tuned_xgboost:xgboost_tuned" → { round: "r3_tuned_xgboost", name: "xgboost_tuned" }. */
export function splitSetup(label: string): { round: string; name: string } {
  const i = label.indexOf(":");
  return i < 0 ? { round: "", name: label } : { round: label.slice(0, i), name: label.slice(i + 1) };
}

/** A snake_case key as a readable label: "wmape_mean" → "WMAPE mean". */
export function humanize(key: string): string {
  const ACRONYMS: Record<string, string> = {
    wmape: "WMAPE",
    mape: "MAPE",
    p10: "P10",
    p50: "P50",
    p90: "P90",
    yhat: "Forecast",
    eur: "EUR",
    dow: "Day of week",
    isodow: "Day of week",
    id: "ID",
  };
  const words = key.split("_").filter(Boolean);
  const out = words.map((w, i) => ACRONYMS[w] ?? (i === 0 ? w.charAt(0).toUpperCase() + w.slice(1) : w));
  return out.join(" ");
}

/** Format a table cell by its column name: shares as %, costs as EUR, counts as integers. */
export function cell(key: string, value: unknown): string {
  if (value === null || value === undefined || value === "") return DASH;
  if (typeof value === "boolean") return value ? "yes" : "no";
  if (typeof value !== "number") return String(value);
  const k = key.toLowerCase();
  if (/(wmape|mape|bias|service_level|share|_pct|^pct)/.test(k)) return k.includes("bias") ? signedPct(value, 2) : pct(value);
  if (/cost|eur|wage/.test(k)) return eur(value, { cents: Math.abs(value) < 100 && !Number.isInteger(value) });
  if (k === "importance") return pct(value, 1);
  if (k === "horizon" || k === "n" || /^n_/.test(k) || k === "workers" || k === "headcount") return int(value);
  if (Number.isInteger(value)) return int(value);
  return Math.abs(value) >= 100 ? int(value) : value.toFixed(2);
}
