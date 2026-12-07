import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/** Shared Recharts styling: axis ticks, grid and margins read the theme's CSS variables. */
export const AXIS = {
  stroke: "var(--line)",
  tick: { fill: "var(--chart-axis)", fontSize: 11, style: { fontVariantNumeric: "tabular-nums" } },
  tickLine: false,
  axisLine: { stroke: "var(--line)", strokeWidth: 1 },
} as const;

/** A very light horizontal grid only. */
export const GRID = { stroke: "var(--chart-grid)", vertical: false } as const;

export const MARGIN = { top: 8, right: 12, bottom: 0, left: 0 } as const;

export interface TooltipItem {
  name?: unknown;
  value?: unknown;
  color?: string;
  dataKey?: unknown;
  payload?: unknown;
  fill?: string;
  stroke?: string;
}

/** The tooltip used by every chart: a label, then one row per series with its colour swatch. */
export function ChartTooltip({
  active,
  payload,
  label,
  labelFormatter,
  valueFormatter,
  footer,
}: {
  active?: boolean;
  payload?: readonly TooltipItem[];
  label?: unknown;
  labelFormatter?: (label: unknown, payload: readonly TooltipItem[]) => ReactNode;
  valueFormatter?: (value: unknown, name: string, item: TooltipItem) => ReactNode;
  footer?: (payload: readonly TooltipItem[]) => ReactNode;
}) {
  if (!active || !payload?.length) return null;
  const rows = payload.filter((p) => p.value !== null && p.value !== undefined && !["__band", "__h"].includes(String(p.dataKey ?? "")));
  return (
    <div className="bg-popover text-popover-foreground shadow-pop min-w-44 rounded-lg border px-3 py-2 text-xs">
      <div className="mb-1.5 max-w-72 leading-snug font-medium">{labelFormatter ? labelFormatter(label, payload) : String(label ?? "")}</div>
      <div className="space-y-1">
        {rows.map((p, i) => {
          const name = String(p.name ?? p.dataKey ?? "");
          return (
            <div key={`${name}-${i}`} className="flex items-center gap-2">
              <span className="size-2 shrink-0 rounded-full" style={{ background: p.color ?? p.stroke ?? p.fill }} />
              <span className="text-muted-foreground min-w-0 flex-1 truncate">{name}</span>
              <span className="ms-3 font-medium tabular-nums">
                {valueFormatter ? valueFormatter(p.value, name, p) : String(p.value)}
              </span>
            </div>
          );
        })}
      </div>
      {footer?.(payload)}
    </div>
  );
}

export interface LegendItem {
  label: ReactNode;
  color: string;
  kind?: "line" | "dashed" | "area" | "square" | "dot";
}

/** A compact HTML legend (more controllable than Recharts' own). */
export function Legend({ items, className }: { items: readonly LegendItem[]; className?: string }) {
  return (
    <ul className={cn("text-muted-foreground flex flex-wrap items-center justify-start gap-x-4 gap-y-1.5 text-xs", className)}>
      {items.map((it, i) => (
        <li key={i} className="inline-flex items-center gap-1.5">
          <Swatch color={it.color} kind={it.kind ?? "square"} />
          {it.label}
        </li>
      ))}
    </ul>
  );
}

function Swatch({ color, kind }: { color: string; kind: NonNullable<LegendItem["kind"]> }) {
  if (kind === "line") return <span className="h-0.5 w-4 rounded" style={{ background: color }} />;
  if (kind === "dashed") return <span className="h-0 w-4 border-t-2 border-dashed" style={{ borderColor: color }} />;
  if (kind === "area") return <span className="h-2.5 w-4 rounded-sm" style={{ background: color }} />;
  if (kind === "dot") return <span className="size-2 rounded-full" style={{ background: color }} />;
  return <span className="size-2.5 rounded-sm" style={{ background: color }} />;
}
