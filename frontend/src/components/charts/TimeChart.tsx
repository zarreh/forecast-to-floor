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
import type { Holiday } from "@/lib/holidays";

import { holidayMarkers } from "./holidayLines";
import { AXIS, ChartTooltip, GRID, Legend, type LegendItem, MARGIN, type TooltipItem } from "./common";

export interface TimeSeries {
  key: string;
  label: string;
  color: string;
  dashed?: boolean;
  width?: number;
}

export type TimeRow = Record<string, string | number | boolean | null | undefined>;

/** Lines over dates, with an optional shaded band (e.g. p10–p90), a vertical marker and dashed holiday lines. */
export function TimeChart({
  data: input,
  x = "date",
  series,
  band,
  marker,
  holidays,
  height = 300,
  valueFormatter = int,
  showLegend = true,
  weekly = false,
  selected,
  selectedLabel = "Selected",
  onSelect,
}: {
  data: readonly object[];
  x?: string;
  series: readonly TimeSeries[];
  band?: { lo: string; hi: string; label: string; color?: string };
  marker?: { x: string; label: string };
  /** Holidays to mark with a dashed line; their names go in the tooltip, not on the chart. */
  holidays?: readonly Holiday[];
  height?: number;
  valueFormatter?: (v: number) => string;
  showLegend?: boolean;
  weekly?: boolean;
  /** A picked x value, marked with a solid line. */
  selected?: string;
  selectedLabel?: string;
  /** Called with the x value under a click or tap; makes the chart clickable. */
  onSelect?: (x: string) => void;
}) {
  const data = input as readonly TimeRow[];
  // A label near the right edge goes on the line's left, so it isn't cut off.
  const nearEnd = selected !== undefined && data.findIndex((r) => String(r[x]) === selected) > data.length * 0.8;
  // The clicked day comes from the click's position on the plot area (a point scale), not from Recharts' tooltip
  // state, which lags a tap by one event.
  const pick = (event: { clientX: number; target: EventTarget } | undefined) => {
    const svg = event?.target instanceof Element ? event.target.closest("svg") : null;
    const clip = svg?.querySelector("clipPath rect");
    if (!event || !svg || !clip || !onSelect || data.length === 0) return;
    const left = svg.getBoundingClientRect().left + Number(clip.getAttribute("x"));
    const width = Number(clip.getAttribute("width")) || 1;
    const i = Math.round(((event.clientX - left) / width) * (data.length - 1));
    const row = data[Math.min(data.length - 1, Math.max(0, i))];
    if (row) onSelect(String(row[x]));
  };
  const rows = data.map((r) => {
    if (!band) return r;
    const lo = r[band.lo];
    const hi = r[band.hi];
    return { ...r, __band: typeof lo === "number" && typeof hi === "number" ? [lo, hi] : null };
  });
  const marks = holidayMarkers(holidays, data.map((r) => String(r[x])), weekly ? 7 : 1);

  const legend: LegendItem[] = series.map((s) => ({ label: s.label, color: s.color, kind: s.dashed ? "dashed" : "line" }));
  if (band) legend.push({ label: band.label, color: band.color ?? "var(--chart-band)", kind: "area" });
  if (marks.count) legend.push({ label: "Holiday", color: "var(--chart-3)", kind: "dashed" });

  return (
    <div className="space-y-3">
      {showLegend && <Legend items={legend} />}
      <div style={{ height }} className="w-full">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart
            data={rows}
            margin={MARGIN}
            onClick={onSelect ? (_state, event) => pick(event) : undefined}
            className={onSelect ? "cursor-pointer" : undefined}
          >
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
                    return marks.labelFormatter(weekly ? `Week of ${fmtDate(d)}` : `${weekday(d)} ${fmtDate(d)}`, d);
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
                stroke="var(--muted)"
                strokeDasharray="6 4"
                label={{ value: marker.label, position: "insideTopRight", fill: "var(--muted)", fontSize: 11 }}
              />
            )}
            {marks.lines}
            {selected && (
              <ReferenceLine
                x={selected}
                stroke="var(--ink)"
                strokeOpacity={0.55}
                strokeWidth={1.5}
                label={{ value: selectedLabel, position: nearEnd ? "insideTopRight" : "insideTopLeft", fill: "var(--ink)", fontSize: 11 }}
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
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
