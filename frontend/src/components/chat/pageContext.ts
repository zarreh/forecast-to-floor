/** What the user is looking at, as published by pages and cards, turned into AG-UI context items. Pure, so tested. */

export type Selection = Record<string, string | number | null | undefined>;

export interface ViewEntry {
  page: string;
  /** Names the card the selection belongs to (e.g. "backtest window"); omitted for page-wide selections. */
  label?: string;
  selection?: Selection;
}

export interface ContextItem {
  description: string;
  value: string;
}

/** Matches the server's per-run limits (api/routes_agent.py). */
const MAX_ITEMS = 4;
const MAX_ITEM_CHARS = 200;

const values = (s: Selection | undefined) =>
  Object.entries(s ?? {}).filter((e): e is [string, string | number] => e[1] !== null && e[1] !== undefined && e[1] !== "");

/** One item for the page, then one per card with a selection: "backtest window: origin 2023-05-15, warehouse Prague_1". */
export function contextItems(entries: readonly ViewEntry[]): ContextItem[] {
  const page = entries[0]?.page;
  if (!page) return [];
  const items: ContextItem[] = [{ description: "page", value: `the ${page} page` }];
  for (const e of entries) {
    if (e.page !== page) continue;
    const parts = values(e.selection).map(([k, v]) => `${k} ${v}`);
    if (!parts.length) continue;
    const text = parts.join(", ");
    items.push({ description: e.label ?? "selection", value: (e.label ? `${e.label}: ${text}` : text).slice(0, MAX_ITEM_CHARS) });
  }
  return items.slice(0, MAX_ITEMS);
}

/** A short label for the chip above the composer, e.g. "Forecast · Munich_1". */
export function contextSummary(entries: readonly ViewEntry[]): string | null {
  const page = entries[0]?.page;
  if (!page) return null;
  const first = entries.filter((e) => e.page === page).flatMap((e) => values(e.selection).map(([, v]) => String(v)));
  return [page, ...first.slice(0, 2)].join(" · ");
}
