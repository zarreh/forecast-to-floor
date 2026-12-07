import { Bar, BarChart, CartesianGrid, Cell, ErrorBar, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { AXIS, ChartTooltip, GRID, Legend, type TooltipItem } from "./common";

export interface BarSeries {
  key: string;
  label: string;
  color: string;
  /** Key holding ± error (e.g. a standard deviation) for whiskers. */
  errorKey?: string;
}

export type BarRow = Record<string, string | number | boolean | null | undefined>;

/** Grouped or stacked bars, vertical or horizontal, with optional per-bar colours and error whiskers. */
export function BarsChart({
  data: input,
  category,
  series,
  layout = "vertical-bars",
  stacked = false,
  height = 280,
  valueFormatter,
  axisFormatter,
  categoryFormatter = (v) => String(v),
  barColor,
  showLegend = series.length > 1,
  categoryWidth = 110,
}: {
  data: readonly object[];
  category: string;
  series: readonly BarSeries[];
  /** "vertical-bars" = columns; "horizontal-bars" = rows with the category on the y axis. */
  layout?: "vertical-bars" | "horizontal-bars";
  stacked?: boolean;
  height?: number;
  valueFormatter: (v: number) => string;
  axisFormatter?: (v: number) => string;
  categoryFormatter?: (v: string | number) => string;
  /** Colour each bar of a single-series chart by its row. */
  barColor?: (row: BarRow) => string;
  showLegend?: boolean;
  categoryWidth?: number;
}) {
  const data = input as readonly BarRow[];
  const horizontal = layout === "horizontal-bars";
  const fmtAxis = axisFormatter ?? valueFormatter;
  return (
    <div className="space-y-3">
      {showLegend && <Legend items={series.map((s) => ({ label: s.label, color: s.color }))} />}
      <div style={{ height }} className="w-full">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart
            data={data as BarRow[]}
            layout={horizontal ? "vertical" : "horizontal"}
            margin={{ top: 4, right: 16, bottom: 0, left: 0 }}
            barCategoryGap={horizontal ? "22%" : "18%"}
            barGap={2}
          >
            <CartesianGrid {...GRID} vertical={horizontal} horizontal={!horizontal} />
            {horizontal ? (
              <>
                <XAxis type="number" {...AXIS} tickFormatter={fmtAxis} />
                <YAxis
                  type="category"
                  dataKey={category}
                  {...AXIS}
                  width={categoryWidth}
                  tickFormatter={categoryFormatter}
                  interval={0}
                />
              </>
            ) : (
              <>
                <XAxis dataKey={category} {...AXIS} tickFormatter={categoryFormatter} interval="preserveStartEnd" minTickGap={4} />
                <YAxis {...AXIS} width={52} tickFormatter={fmtAxis} />
              </>
            )}
            <Tooltip
              cursor={{ fill: "var(--muted)", opacity: 0.6 }}
              content={(p) => (
                <ChartTooltip
                  active={p.active}
                  payload={p.payload as readonly TooltipItem[] | undefined}
                  label={p.label}
                  labelFormatter={(l) => categoryFormatter(l as string)}
                  valueFormatter={(v, _n, item) => {
                    if (typeof v !== "number") return String(v);
                    const s = series.find((x) => x.key === item.dataKey);
                    const row = item.payload as BarRow | undefined;
                    const err = s?.errorKey ? row?.[s.errorKey] : undefined;
                    return typeof err === "number" ? `${valueFormatter(v)} ± ${valueFormatter(err)}` : valueFormatter(v);
                  }}
                />
              )}
            />
            {series.map((s, si) => (
              <Bar
                key={s.key}
                dataKey={s.key}
                name={s.label}
                fill={s.color}
                stackId={stacked ? "stack" : undefined}
                radius={stacked ? (si === series.length - 1 ? (horizontal ? [0, 3, 3, 0] : [3, 3, 0, 0]) : 0) : horizontal ? [0, 3, 3, 0] : [3, 3, 0, 0]}
                maxBarSize={horizontal ? 22 : 36}
                isAnimationActive={false}
              >
                {barColor && data.map((row, i) => <Cell key={i} fill={barColor(row)} />)}
                {s.errorKey && (
                  <ErrorBar dataKey={s.errorKey} width={4} strokeWidth={1.25} stroke="var(--muted-foreground)" direction={horizontal ? "x" : "y"} />
                )}
              </Bar>
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
