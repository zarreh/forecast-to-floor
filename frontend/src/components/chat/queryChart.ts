/** How a table result's chart is laid out and formatted. The backend (agent/charts.py) chooses the chart; these rules
 * place and label it. Pure, apart from the components, so they're tested. */

import { compact, date, eur, int, splitSetup } from "@/lib/format";
import { familyLabel } from "@/lib/palette";

import type { Row } from "./toolVisual";

export type ChartType = "line" | "bar" | "diverging" | "heatmap" | "multiples" | "scatter" | "tiles" | "waterfall";
export const CHART_TYPES: readonly ChartType[] = ["line", "bar", "diverging", "heatmap", "multiples", "scatter", "tiles", "waterfall"];

export interface ChartSpec {
  type: ChartType;
  x?: string;
  y?: string[];
  series?: string;
}

/** A table this long or shorter shows under its chart; a longer one opens from a toggle (the chat is narrow). */
export const SHOWN_ROWS = 6;
/** Bars past this many are clutter; the table holds them all. */
export const MAX_BARS = 15;
/** Bars lie on their side past this many, or when a label is longer than LONG_LABEL, so every label can be read. */
export const UPRIGHT_BARS = 8;
const LONG_LABEL = 14;
/** A measure more than this many times larger or smaller than the first goes on a right-hand axis. */
const SCALE_GAP = 10;

const PCT = /(wmape|mape|bias|service_level|share|_pct$|^pct|percent)/;
const EUR = /(cost|eur|wage|price)/;
const WEEKDAY = /^(dow|isodow|day_of_week|weekday)$/;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
// Postgres: DOW is 0 (Sun) to 6, ISODOW 1 (Mon) to 7 (Sun); both read the same through this table.
const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export const text = (value: unknown): string => (typeof value === "string" || typeof value === "number" ? String(value) : "");

const values = (rows: readonly Row[], column: string) => rows.map((r) => r[column]).filter((v) => v !== null && v !== undefined);

/** Days ("2024-03-15", timestamps too) or months ("2024-03"). */
const DATED = /^\d{4}-\d{2}(-\d{2}|$)/;

export function isDated(rows: readonly Row[], column: string): boolean {
  const vs = values(rows, column);
  return vs.length > 0 && vs.every((v) => typeof v === "string" && DATED.test(v));
}

export const isNumeric = (rows: readonly Row[], column: string): boolean => {
  const vs = values(rows, column);
  return vs.length > 0 && vs.every((v) => typeof v === "number");
};

/** The chart spec of a payload, if it's one this app can draw from these rows. */
export function chartSpec(value: unknown, rows: readonly Row[]): ChartSpec | null {
  if (!value || typeof value !== "object") return null;
  const c = value as Record<string, unknown>;
  if (!CHART_TYPES.includes(c.type as ChartType) || !rows.length) return null;
  const columns = new Set(rows.flatMap((r) => Object.keys(r)));
  const x = typeof c.x === "string" ? c.x : undefined;
  const y = Array.isArray(c.y) ? c.y.filter((v): v is string => typeof v === "string") : undefined;
  const series = typeof c.series === "string" && c.series ? c.series : undefined;
  if (c.type !== "tiles" && (!x || !columns.has(x) || !y?.length || !y.every((k) => columns.has(k)))) return null;
  if (series && !columns.has(series)) return null;
  return { type: c.type as ChartType, ...(x ? { x } : {}), ...(y ? { y } : {}), ...(series ? { series } : {}) };
}

export interface Formatter {
  /** In tooltips and tiles: "4.88%", "€1,305,550", "12,319". */
  full: (v: number) => string;
  /** On axes and bar labels: "4.9%", "€1.3M", "12K". */
  short: (v: number) => string;
}

/** Formatters for a column, by its name and values. Shares are stored as fractions (0.049); a share column whose values
 * run past 1.5 was already multiplied by 100 in SQL, so it's shown as is. */
export function formatterFor(column: string | undefined, rows: readonly Row[] = []): Formatter {
  const k = (column ?? "").toLowerCase();
  if (PCT.test(k)) {
    const scale = values(rows, column ?? "").some((v) => typeof v === "number" && Math.abs(v) > 1.5) ? 1 : 100;
    const signed = k.includes("bias");
    const fmt = (v: number, digits: number) => {
      const s = (v * scale).toFixed(digits);
      return `${signed && v > 0 ? "+" : ""}${Number(s) === 0 ? (0).toFixed(digits) : s}%`;
    };
    return { full: (v) => fmt(v, 2), short: (v) => `${Number((v * scale).toFixed(1))}%` };
  }
  if (EUR.test(k)) return { full: (v) => eur(v, { cents: Math.abs(v) < 100 && !Number.isInteger(v) }), short: (v) => eur(v, { compact: true }) };
  const small = (v: number) => (Number.isInteger(v) ? int(v) : String(Number(v.toFixed(2))));
  return { full: (v) => (Math.abs(v) >= 100 ? int(v) : small(v)), short: (v) => (Math.abs(v) >= 1000 ? compact(v) : small(v)) };
}

/** A category or date as a label: weekday and month numbers by name, dates short, setups without their round. */
export function categoryText(column: string, value: unknown, long = false): string {
  if (value === null || value === undefined) return "";
  const k = column.toLowerCase();
  if (typeof value === "number" && Number.isInteger(value)) {
    if (WEEKDAY.test(k) && value >= 0 && value <= 7) return DAYS[value] ?? String(value);
    if (k === "month" && value >= 1 && value <= 12) return MONTHS[value - 1] ?? String(value);
  }
  if (typeof value === "string") {
    if (/^\d{4}-\d{2}-\d{2}/.test(value)) return date(value, long ? "long" : "short");
    const ym = /^(\d{4})-(\d{2})$/.exec(value);
    if (ym) return `${MONTHS[Number(ym[2]) - 1] ?? ym[2]} ${ym[1]}`;
    if (k === "setup") return splitSetup(value).name;
    if (k === "model_type") return familyLabel(value);
  }
  return text(value);
}

/** Line or bar data: with `series`, one row per x and a column per series value (of the first measure); otherwise the
 * rows as they are, bars cut to the first MAX_BARS. A line over dates runs oldest first, whatever the rows' order. */
export function plotted(rows: readonly Row[], chart: ChartSpec): { data: Row[]; keys: string[] } {
  const x = chart.x ?? "";
  const y = chart.y ?? [];
  // A line over dates runs oldest first; numeric categories (weekdays, months, years) run in their order.
  const ordered =
    chart.type === "line" && isDated(rows, x)
      ? [...rows].sort((a, b) => text(a[x]).localeCompare(text(b[x])))
      : isNumeric(rows, x)
        ? [...rows].sort((a, b) => Number(a[x]) - Number(b[x]))
        : [...rows];
  const bars = chart.type === "bar" || chart.type === "diverging";
  if (!chart.series) return { data: bars ? ordered.slice(0, MAX_BARS) : ordered, keys: y };
  const series = chart.series;
  const byX = new Map<string, Row>();
  const keys: string[] = [];
  for (const row of ordered) {
    const key = text(row[series]);
    if (!keys.includes(key)) keys.push(key);
    const point = byX.get(text(row[x])) ?? { [x]: row[x] ?? null };
    point[key] = row[y[0] ?? ""] ?? null;
    byX.set(text(row[x]), point);
  }
  return { data: [...byX.values()], keys };
}

/** The keys to plot on a right-hand axis: those on a scale more than SCALE_GAP times off the first key's. */
export function rightAxis(data: readonly Row[], keys: readonly string[]): Set<string> {
  const peak = (key: string) => Math.max(0, ...data.map((row) => Math.abs(Number(row[key]) || 0)));
  const first = peak(keys[0] ?? "");
  return new Set(
    keys.slice(1).filter((key) => {
      const other = peak(key);
      return first > 0 && other > 0 && Math.max(first / other, other / first) > SCALE_GAP;
    }),
  );
}

export function horizontalBars(rows: readonly Row[], x: string): boolean {
  return rows.length > UPRIGHT_BARS || rows.some((row) => categoryText(x, row[x]).length > LONG_LABEL);
}

const numbers = (rows: readonly Row[], key: string) => rows.map((row) => (typeof row[key] === "number" ? (row[key] as number) : null));

/** The bar to pick out: the largest, such as the worst error or the busiest day. -1 when there's no number. */
export function highlighted(rows: readonly Row[], key: string): number {
  const sizes = numbers(rows, key).map((v) => (v === null ? -1 : Math.abs(v)));
  const top = Math.max(-1, ...sizes);
  return top < 0 ? -1 : sizes.indexOf(top);
}

/** The average line on WMAPE bars, so the worst stand out against it; none for other measures. */
export function average(rows: readonly Row[], key: string): number | null {
  if (!/wmape/i.test(key)) return null;
  const vs = numbers(rows, key).filter((v): v is number => v !== null);
  return vs.length > 1 ? vs.reduce((a, b) => a + b, 0) / vs.length : null;
}

/** The points of a line worth a label: its peak and its latest value, by index; null for a short line. */
export function landmarks(rows: readonly Row[], key: string): { peak: number; latest: number } | null {
  const vs = numbers(rows, key);
  const latest = vs.findLastIndex((v) => v !== null);
  if (vs.filter((v) => v !== null).length < 3) return null;
  const peak = vs.reduce<number>((best, v, i) => (v !== null && v > (vs[best] ?? -Infinity) ? i : best), latest);
  return { peak, latest };
}

/** Small multiples: the rows split into one line per series value, in x order, with the scale they share. */
export function facets(rows: readonly Row[], chart: ChartSpec): { facets: { name: string; rows: Row[] }[]; domain: [number, number] } {
  const x = chart.x ?? "";
  const y = chart.y?.[0] ?? "";
  const byName = new Map<string, Row[]>();
  const sorted = isDated(rows, x) ? [...rows].sort((a, b) => text(a[x]).localeCompare(text(b[x]))) : rows;
  for (const row of sorted) {
    const name = text(row[chart.series ?? ""]);
    byName.set(name, [...(byName.get(name) ?? []), row]);
  }
  const vs = numbers(rows, y).filter((v): v is number => v !== null);
  return { facets: [...byName].map(([name, facetRows]) => ({ name, rows: facetRows })), domain: [Math.min(0, ...vs), Math.max(0, ...vs)] };
}

/** A heatmap's grid: its columns (x, dates oldest first) and rows (series), each cell's value, and the range. */
export function grid(rows: readonly Row[], chart: ChartSpec) {
  const x = chart.x ?? "";
  const series = chart.series ?? "";
  const y = chart.y?.[0] ?? "";
  const unique = (column: string) => [...new Set(rows.map((row) => text(row[column])))];
  const columns = isDated(rows, x) ? unique(x).sort() : unique(x);
  const cells = new Map(rows.map((row) => [`${text(row[series])}\u0000${text(row[x])}`, row[y]]));
  const vs = numbers(rows, y).filter((v): v is number => v !== null);
  return {
    columns,
    rows: unique(series),
    value: (row: string, column: string) => {
      const v = cells.get(`${row}\u0000${column}`);
      return typeof v === "number" ? v : null;
    },
    min: vs.length ? Math.min(...vs) : 0,
    max: vs.length ? Math.max(...vs) : 0,
  };
}

/** A cell's colour: the accent, stronger for larger values; a range that crosses 0 runs blue below 0 to red above. */
export function heat(value: number | null, min: number, max: number): string {
  if (value === null) return "transparent";
  const share = (part: number, whole: number) => Math.round(12 + 82 * (whole === 0 ? 0 : Math.abs(part / whole)));
  if (min < 0 && max > 0) {
    return value < 0
      ? `color-mix(in oklab, var(--chart-8) ${share(value, min)}%, var(--surface))`
      : `color-mix(in oklab, var(--chart-1) ${share(value, max)}%, var(--surface))`;
  }
  return `color-mix(in oklab, var(--chart-1) ${share(value - min, max - min)}%, var(--surface))`;
}

/** Scatter points grouped by series (one group without one), x and y numeric. */
export function scatterGroups(rows: readonly Row[], chart: ChartSpec): { name: string; points: Row[] }[] {
  const x = chart.x ?? "";
  const y = chart.y?.[0] ?? "";
  const valid = rows.filter((r) => typeof r[x] === "number" && typeof r[y] === "number");
  if (!chart.series) return [{ name: y, points: valid }];
  const groups = new Map<string, Row[]>();
  for (const r of valid) groups.set(text(r[chart.series]), [...(groups.get(text(r[chart.series])) ?? []), r]);
  return [...groups].map(([name, points]) => ({ name, points }));
}

/** Whether the rows show under the chart, behind a toggle, or not at all (tiles already show their one row). */
export function tableMode(chart: ChartSpec, rows: readonly Row[]): "shown" | "toggle" | "none" {
  if (chart.type === "tiles") return "none";
  return rows.length <= SHOWN_ROWS ? "shown" : "toggle";
}

export interface WaterfallStep {
  label: string;
  /** Where the bar starts and ends on the value axis. */
  range: [number, number];
  value: number;
  kind: "total" | "up" | "down";
  /** The running total once this step is applied. */
  after: number;
}

/** A running total as floating bars: the first and last rows are totals, the rows between step up or down from the
 * previous total. Totals start at the axis floor, which sits just below the lowest running total rather than at 0, so
 * steps a fraction of the total stay visible. */
export function waterfall(rows: readonly Row[], chart: ChartSpec): { steps: WaterfallStep[]; domain: [number, number] } {
  const x = chart.x ?? "";
  const y = chart.y?.[0] ?? "";
  const points = rows.filter((r) => typeof r[y] === "number");
  if (points.length < 2) return { steps: [], domain: [0, 1] };
  const totals = new Set([0, points.length - 1]);
  let running = 0;
  const raw = points.map((r, i) => {
    const value = Number(r[y]);
    const start = totals.has(i) ? 0 : running;
    running = totals.has(i) ? value : running + value;
    return { label: text(r[x]), value, start, end: running, kind: totals.has(i) ? ("total" as const) : value >= 0 ? ("up" as const) : ("down" as const) };
  });
  const ends = raw.flatMap((s) => (s.kind === "total" ? [s.end] : [s.start, s.end]));
  const lo = Math.min(...ends);
  const hi = Math.max(...ends);
  const pad = (hi - lo) * 0.6 || Math.abs(hi) * 0.05 || 1;
  const floor = lo >= 0 ? Math.max(0, lo - pad) : lo - pad;
  const steps = raw.map((s) => ({
    label: s.label,
    value: s.value,
    kind: s.kind,
    after: s.end,
    range: (s.kind === "total" ? [floor, s.end] : [Math.min(s.start, s.end), Math.max(s.start, s.end)]) as [number, number],
  }));
  return { steps, domain: [floor, hi + (hi - floor) * 0.04] };
}
