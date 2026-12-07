import { Bar, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import type { Holiday } from "@/lib/holidays";
import { COST_COLOR } from "@/lib/palette";
import { compact, date as fmtDate, hours, weekday } from "@/lib/format";

import { holidayMarkers } from "./holidayLines";
import { AXIS, ChartTooltip, GRID, Legend, MARGIN, type TooltipItem } from "./common";

export interface DailyHours {
  date: string;
  required: number;
  rostered: number;
  overtime: number;
  temp: number;
  unmet: number;
}

const STACK = [
  { key: "rostered", label: "Rostered (permanent)", color: COST_COLOR.roster },
  { key: "overtime", label: "Overtime", color: COST_COLOR.overtime },
  { key: "temp", label: "Temps", color: COST_COLOR.temp },
  { key: "unmet", label: "Unmet", color: COST_COLOR.unmet },
] as const;

/** How each day's required hours are covered: stacked sources against the required line. */
export function DailyHoursChart({ data, height = 300, holidays }: { data: readonly DailyHours[]; height?: number; holidays?: readonly Holiday[] }) {
  const marks = holidayMarkers(holidays, data.map((d) => d.date));
  return (
    <div className="space-y-3">
      <Legend
        items={[
          ...STACK.map((s) => ({ label: s.label, color: s.color })),
          { label: "Required", color: "var(--chart-actual)", kind: "line" as const },
          ...(marks.count ? [{ label: "Holiday", color: "var(--chart-3)", kind: "dashed" as const }] : []),
        ]}
      />
      <div style={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data as DailyHours[]} margin={MARGIN} barCategoryGap="12%">
            <CartesianGrid {...GRID} />
            <XAxis dataKey="date" {...AXIS} minTickGap={24} tickFormatter={(v: string) => fmtDate(v, "short")} />
            <YAxis {...AXIS} width={48} tickFormatter={(v: number) => compact(v)} />
            <Tooltip
              cursor={{ fill: "var(--subtle)", opacity: 0.8 }}
              content={(p) => (
                <ChartTooltip
                  active={p.active}
                  payload={p.payload as readonly TooltipItem[] | undefined}
                  label={p.label}
                  labelFormatter={(l) => marks.labelFormatter(`${weekday(String(l))} ${fmtDate(String(l))}`, l)}
                  valueFormatter={(v) => (typeof v === "number" ? hours(v) : String(v))}
                />
              )}
            />
            {marks.lines}
            {STACK.map((s, i) => (
              <Bar
                key={s.key}
                dataKey={s.key}
                name={s.label}
                stackId="h"
                fill={s.color}
                isAnimationActive={false}
                radius={i === STACK.length - 1 ? [2, 2, 0, 0] : 0}
              />
            ))}
            <Line
              dataKey="required"
              name="Required"
              stroke="var(--chart-actual)"
              strokeWidth={1.75}
              dot={false}
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
