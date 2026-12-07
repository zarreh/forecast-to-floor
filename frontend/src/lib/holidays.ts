/** Holiday marks for dated charts, after ironfe's holidayMarkers: one faint dashed line per holiday, names in the tooltip. */

export interface Holiday {
  date: string;
  name: string;
}

const DAY_MS = 86_400_000;
/** Past this many marks the lines are drawn fainter so a few years of weeks stay readable. */
export const MANY_HOLIDAYS = 20;

const day = (iso: string) => Date.parse(iso.slice(0, 10));

/**
 * The chart point each holiday belongs to: the last point on or before it that is less than `spanDays` earlier.
 * Daily points use a span of 1 (exact match); weekly points labelled by their Monday use 7.
 */
export function holidayNames(holidays: readonly Holiday[], xs: readonly string[], spanDays: number): Map<string, string[]> {
  const points = xs.map((x) => ({ x, ms: day(x) })).sort((a, b) => a.ms - b.ms);
  const names = new Map<string, string[]>();
  for (const h of holidays) {
    const ms = day(h.date);
    let hit: string | undefined;
    for (const p of points) {
      if (p.ms > ms) break;
      if (ms - p.ms < spanDays * DAY_MS) hit = p.x;
    }
    if (!hit) continue;
    const held = names.get(hit) ?? [];
    if (!held.includes(h.name)) held.push(h.name);
    names.set(hit, held);
  }
  return names;
}

/** Holidays from rows that carry a `holiday_name`, as the Forecast page's actuals and forecast do. */
export function holidaysFromRows(rows: readonly object[], dateKey = "date", nameKey = "holiday_name"): Holiday[] {
  const out: Holiday[] = [];
  for (const r of rows as readonly Record<string, unknown>[]) {
    const name = r[nameKey];
    const d = r[dateKey];
    if (typeof name === "string" && name && typeof d === "string") out.push({ date: d, name });
  }
  return out;
}

/** The tooltip's date label with the holiday names appended: "Mar 29 · Good Friday". */
export function withHolidayNames(label: string, names: readonly string[] | undefined): string {
  return names?.length ? `${label} · ${names.join(", ")}` : label;
}
