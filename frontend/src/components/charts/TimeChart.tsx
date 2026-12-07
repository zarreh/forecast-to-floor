import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { compact, date as fmtDate, int, weekday } from "@/lib/format";

import { AXIS, ChartTooltip, GRID, Legend, type LegendItem, MARGIN, type TooltipItem } from "./common";

export interface TimeSeries {
  key: string;
  label: string;
  color: string;
  dashed?: boolean;
  width?: number;
}

export type TimeRow = Record<string, string | number | boolean | null | undefined>;

/** Lines over dates, with an optional shaded band (e.g. p10–p90), a vertical marker and holiday dots. */
export function TimeChart({
  data: input,
  x = "date",
  series,
  band,
  marker,
  holidayKey,
  holidayY,
  height = 300,
  valueFormatter = int,
  showLegend = true,
  weekly = false,
}: {
  data: readonly object[];
  x?: string;
  series: readonly TimeSeries[];
  band?: { lo: string; hi: string; label: string; color?: string };
  marker?: { x: string; label: string };
  holidayKey?: string;
  /** Which series a holiday dot sits on. */
  holidayY?: string;
  height?: number;
  valueFormatter?: (v: number) => string;
  showLegend?: boolean;
  weekly?: boolean;
}) {
  const data = input as readonly TimeRow[];
  const rows = data.map((r) => {
    const out: Record<string, unknown> = { ...r };
    if (band) {
      const lo = r[band.lo];
      const hi = r[band.hi];
      out.__band = typeof lo === "number" && typeof hi === "number" ? [lo, hi] : null;
    }
    if (holidayKey && holidayY && r[holidayKey] && typeof r[holidayY] === "number") {
      out.__h = r[holidayY];
    }
    return out;
  });
  const nHolidays = rows.filter((r) => r.__h !== undefined).length;

  const legend: LegendItem[] = series.map((s) => ({ label: s.label, color: s.color, kind: s.dashed ? "dashed" : "line" }));
  if (band) legend.push({ label: band.label, color: band.color ?? "var(--chart-band)", kind: "area" });
  if (nHolidays) legend.push({ label: "Holiday", color: "var(--chart-holiday)", kind: "dot" });

  return (
    <div className="space-y-3">
      {showLegend && <Legend items={legend} />}
      <div style={{ height }} className="w-full">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={rows} margin={MARGIN}>
            <CartesianGrid {...GRID} />
            <XAxis
              dataKey={x}
              {...AXIS}
              minTickGap={28}
              tickFormatter={(v: string) => fmtDate(v, weekly || data.length > 200 ? "month" : "short")}
              allowDuplicatedCategory={false}
            />
            <YAxis {...AXIS} width={48} tickFormatter={(v: number) => compact(v)} domain={["auto", "auto"]} />
            <Tooltip
              cursor={{ stroke: "var(--border-strong)", strokeDasharray: "3 3" }}
              content={(p) => (
                <ChartTooltip
                  active={p.active}
                  payload={p.payload as readonly TooltipItem[] | undefined}
                  label={p.label}
                  labelFormatter={(l) => {
                    const d = String(l);
                    const row = data.find((r) => r[x] === d);
                    const hol = holidayKey && row?.[holidayKey];
                    return (
                      <span>
                        {weekly ? `Week of ${fmtDate(d)}` : `${weekday(d)} ${fmtDate(d)}`}
                        {hol ? <span className="text-[var(--chart-holiday)]"> · {String(hol)}</span> : null}
                      </span>
                    );
                  }}
                  valueFormatter={(v) => (typeof v === "number" ? valueFormatter(v) : String(v))}
                  footer={(payload) => {
                    if (!band) return null;
                    const row = payload[0]?.payload as TimeRow | undefined;
                    const lo = row?.[band.lo];
                    const hi = row?.[band.hi];
                    if (typeof lo !== "number" || typeof hi !== "number") return null;
                    return (
                      <div className="text-muted-foreground mt-1.5 border-t pt-1.5 tabular-nums">
                        {band.label}: {valueFormatter(lo)} – {valueFormatter(hi)}
                      </div>
                    );
                  }}
                />
              )}
            />
            {band && (
              <Area
                dataKey="__band"
                stroke="none"
                fill={band.color ?? "var(--chart-band)"}
                fillOpacity={1}
                isAnimationActive={false}
                activeDot={false}
                connectNulls={false}
              />
            )}
            {marker && (
              <ReferenceLine
                x={marker.x}
                stroke="var(--muted-foreground)"
                strokeDasharray="4 4"
                label={{ value: marker.label, position: "insideTopRight", fill: "var(--muted-foreground)", fontSize: 11 }}
              />
            )}
            {series.map((s) => (
              <Line
                key={s.key}
                dataKey={s.key}
                name={s.label}
                stroke={s.color}
                strokeWidth={s.width ?? 1.75}
                strokeDasharray={s.dashed ? "5 4" : undefined}
                dot={false}
                activeDot={{ r: 3.5, strokeWidth: 0 }}
                isAnimationActive={false}
                connectNulls={false}
              />
            ))}
            {nHolidays > 0 && (
              <Line
                dataKey="__h"
                name="Holiday"
                stroke="none"
                legendType="none"
                isAnimationActive={false}
                activeDot={false}
                dot={(props: { cx?: number; cy?: number; value?: unknown; index?: number }) =>
                  typeof props.value === "number" ? (
                    <circle key={props.index} cx={props.cx} cy={props.cy} r={3.5} fill="var(--chart-holiday)" stroke="var(--card)" strokeWidth={1.5} />
                  ) : (
                    <g key={props.index} />
                  )
                }
              />
            )}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
