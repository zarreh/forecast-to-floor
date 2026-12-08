import { useId } from "react";
import {
  Area,
  AreaChart,
  Bar,
  CartesianGrid,
  Cell,
  ComposedChart,
  LabelList,
  Line,
  ReferenceDot,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";

import {
  average,
  categoryText,
  type ChartSpec,
  facets,
  formatterFor,
  grid,
  heat,
  highlighted,
  horizontalBars,
  isDated,
  landmarks,
  plotted,
  rightAxis,
  scatterGroups,
  text,
  waterfall,
  type WaterfallStep,
} from "@/components/chat/queryChart";
import type { Row } from "@/components/chat/toolVisual";
import { humanize } from "@/lib/format";
import { seriesColor } from "@/lib/palette";
import { cn } from "@/lib/utils";

import { AXIS, ChartTooltip, GRID, Legend, type TooltipItem } from "./common";

const BAR_ROW = 26;
const LABEL_CHARS = 26;
const shorten = (s: string) => (s.length > LABEL_CHARS ? `${s.slice(0, LABEL_CHARS - 1)}…` : s);
const muted = { fill: "var(--muted)", fontSize: 11 };

/** Line, bar and diverging charts of a table result.
 * - A single line gets a red gradient fill, its peak and latest value labelled.
 * - Bars lie on their side when there are many or their labels are long, carry their values and pick out the largest;
 *   WMAPE bars get an average line. Diverging bars run red above 0 and blue below.
 * - A measure on a very different scale from the first gets a right-hand axis. */
function CartesianQuery({ chart, rows, height }: { chart: ChartSpec; rows: readonly Row[]; height: number }) {
  const gradient = `fill-${useId().replace(/\W/g, "")}`;
  const x = chart.x ?? "";
  const { data, keys } = plotted(rows, chart);
  const diverging = chart.type === "diverging";
  const bars = chart.type === "bar" || diverging;
  const horizontal = bars && horizontalBars(data, x);
  const dated = isDated(data, x);
  const long = dated && data.length > 120;
  // With a series, every key plots the one measure.
  const unitOf = (key: string | undefined) => (chart.series ? chart.y?.[0] : key);
  const fmt = (key: string | undefined) => formatterFor(unitOf(key), rows);
  const named = (key: string) => (chart.series ? categoryText(chart.series, key) || key : humanize(key));
  const single = keys.length === 1 && !chart.series ? keys[0] : undefined;
  const right = rightAxis(data, keys);
  const top = single && bars && !diverging ? highlighted(data, single) : -1;
  const mean = single && bars ? average(data, single) : null;
  const points = single && !bars ? landmarks(data, single) : null;
  // Bars over dates are a ranking of days from different years, so they keep the year.
  const label = (v: unknown) => (dated ? categoryText(x, v, bars) : shorten(categoryText(x, v)));
  const tick = (v: unknown) => (long ? categoryText(x, v, true).replace(/^(\w{3}) \d+, (\d{4})$/, "$1 $2") : label(v));
  const color = (i: number) => (single && !bars ? "var(--chart-1)" : seriesColor(i));
  const barColor = (row: Row | undefined, j: number) => {
    if (diverging) return Number(row?.[single ?? ""]) >= 0 ? "var(--chart-1)" : "var(--chart-8)";
    return j === top ? "var(--chart-1)" : "var(--chart-muted)";
  };
  const pointLabel = (i: number, caption: string) => {
    const value = data[i]?.[single ?? ""];
    return typeof value === "number" ? (
      <ReferenceDot
        key={caption}
        x={text(data[i]?.[x])}
        y={value}
        r={4}
        fill="var(--chart-1)"
        stroke="var(--surface)"
        strokeWidth={1.5}
        label={{ value: `${caption} ${fmt(single).short(value)}`, position: i >= data.length * 0.85 ? "left" : "top", ...muted }}
      />
    ) : null;
  };

  const categoryAxis = horizontal ? (
    <YAxis
      type="category"
      dataKey={x}
      {...AXIS}
      axisLine={false}
      width={Math.min(170, 14 + 6.2 * Math.max(...data.map((row) => label(row[x]).length)))}
      tickFormatter={label}
      interval={0}
    />
  ) : (
    <XAxis dataKey={x} {...AXIS} tickFormatter={tick} minTickGap={bars ? 4 : 22} />
  );
  const valueAxis = horizontal ? (
    <XAxis type="number" {...AXIS} tickFormatter={(v: number) => fmt(keys[0]).short(v)} />
  ) : (
    <YAxis {...AXIS} axisLine={false} tickFormatter={(v: number) => fmt(keys[0]).short(v)} width={52} domain={bars ? undefined : ["auto", "auto"]} />
  );

  return (
    <div className="space-y-2">
      {keys.length > 1 && <Legend items={keys.map((k, i) => ({ label: named(k), color: seriesColor(i), kind: bars ? "square" : "line" }))} />}
      {diverging && (
        <Legend
          items={[
            { label: "Over: forecast above actuals", color: "var(--chart-1)" },
            { label: "Under: forecast below actuals", color: "var(--chart-8)" },
          ]}
        />
      )}
      <ResponsiveContainer width="100%" height={horizontal ? Math.max(120, data.length * BAR_ROW + 40) : height}>
        <ComposedChart
          data={data}
          layout={horizontal ? "vertical" : "horizontal"}
          margin={{ top: points || mean !== null || (bars && single && !horizontal) ? 22 : 8, right: horizontal ? 52 : 12, bottom: 0, left: 0 }}
        >
          <defs>
            <linearGradient id={gradient} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--chart-1)" stopOpacity={0.26} />
              <stop offset="100%" stopColor="var(--chart-1)" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid {...GRID} vertical={horizontal} horizontal={!horizontal} />
          {categoryAxis}
          {valueAxis}
          {right.size > 0 && (
            <YAxis yAxisId="right" orientation="right" {...AXIS} axisLine={false} width={52} tickFormatter={(v: number) => fmt([...right][0]).short(v)} />
          )}
          <Tooltip
            cursor={bars ? { fill: "var(--line)", fillOpacity: 0.35 } : { stroke: "var(--border-strong)", strokeDasharray: "3 3" }}
            content={(p) => (
              <ChartTooltip
                active={p.active}
                payload={p.payload as readonly TooltipItem[] | undefined}
                label={p.label}
                labelFormatter={(l) => categoryText(x, l, true)}
                valueFormatter={(v, _name, item) => (typeof v === "number" ? fmt(String(item.dataKey ?? "")).full(v) : String(v))}
              />
            )}
          />
          {keys.map((key, i) => {
            const axis = right.has(key) ? "right" : 0;
            if (bars) {
              return (
                <Bar
                  key={key}
                  yAxisId={horizontal ? undefined : axis}
                  dataKey={key}
                  name={named(key)}
                  fill={seriesColor(i)}
                  maxBarSize={36}
                  radius={horizontal ? [0, 4, 4, 0] : [4, 4, 0, 0]}
                  isAnimationActive={false}
                >
                  {single && data.map((row, j) => <Cell key={j} fill={barColor(row, j)} />)}
                  {single && (
                    <LabelList
                      dataKey={key}
                      position={horizontal ? "right" : "top"}
                      formatter={(v: unknown) => (typeof v === "number" ? fmt(single).short(v) : "")}
                      {...muted}
                    />
                  )}
                </Bar>
              );
            }
            const dot = data.length <= 24 ? { r: 3, fill: color(i), strokeWidth: 0 } : false;
            return single ? (
              <Area
                key={key}
                yAxisId={axis}
                type="monotone"
                dataKey={key}
                name={named(key)}
                stroke={color(i)}
                strokeWidth={2.25}
                fill={`url(#${gradient})`}
                dot={dot}
                activeDot={{ r: 4 }}
                connectNulls
                isAnimationActive={false}
              />
            ) : (
              <Line
                key={key}
                yAxisId={axis}
                type="monotone"
                dataKey={key}
                name={named(key)}
                stroke={color(i)}
                strokeWidth={2}
                dot={dot}
                activeDot={{ r: 4 }}
                connectNulls
                isAnimationActive={false}
              />
            );
          })}
          {diverging &&
            (horizontal ? <ReferenceLine x={0} stroke="var(--ink)" strokeOpacity={0.5} /> : <ReferenceLine y={0} stroke="var(--ink)" strokeOpacity={0.5} />)}
          {mean !== null &&
            (horizontal ? (
              <ReferenceLine x={mean} stroke="var(--ink)" strokeOpacity={0.45} strokeDasharray="4 3" label={{ value: `Average ${fmt(single).short(mean)}`, position: "top", ...muted }} />
            ) : (
              <ReferenceLine y={mean} stroke="var(--ink)" strokeOpacity={0.45} strokeDasharray="4 3" label={{ value: `Average ${fmt(single).short(mean)}`, position: "insideTopRight", ...muted }} />
            ))}
          {points && (points.peak === points.latest ? pointLabel(points.latest, "Peak and latest") : [pointLabel(points.peak, "Peak"), pointLabel(points.latest, "Latest")])}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

/** One measure against another, a colour per series value. */
function ScatterQuery({ chart, rows, height }: { chart: ChartSpec; rows: readonly Row[]; height: number }) {
  const x = chart.x ?? "";
  const y = chart.y?.[0] ?? "";
  const groups = scatterGroups(rows, chart);
  const fx = formatterFor(x, rows);
  const fy = formatterFor(y, rows);
  return (
    <div className="space-y-2">
      {chart.series && <Legend items={groups.map((g, i) => ({ label: g.name, color: seriesColor(i), kind: "dot" }))} />}
      <ResponsiveContainer width="100%" height={height}>
        <ScatterChart margin={{ top: 8, right: 12, bottom: 16, left: 0 }}>
          <CartesianGrid {...GRID} vertical />
          <XAxis
            type="number"
            dataKey={x}
            name={humanize(x)}
            {...AXIS}
            tickFormatter={(v: number) => fx.short(v)}
            domain={["auto", "auto"]}
            label={{ value: humanize(x), position: "insideBottom", offset: -10, ...muted }}
          />
          <YAxis type="number" dataKey={y} name={humanize(y)} {...AXIS} axisLine={false} width={52} tickFormatter={(v: number) => fy.short(v)} domain={["auto", "auto"]} />
          <ZAxis range={[28, 28]} />
          <Tooltip
            cursor={{ strokeDasharray: "3 3", stroke: "var(--border-strong)" }}
            content={(p) => {
              const point = (p.payload?.[0] as { payload?: Row } | undefined)?.payload;
              if (!p.active || !point) return null;
              return (
                <ChartTooltip
                  active
                  label={chart.series ? text(point[chart.series]) : humanize(y)}
                  payload={[
                    { name: humanize(x), value: point[x], color: "transparent" },
                    { name: humanize(y), value: point[y], color: "transparent" },
                  ]}
                  valueFormatter={(v, name) => (typeof v === "number" ? (name === humanize(x) ? fx.full(v) : fy.full(v)) : String(v))}
                />
              );
            }}
          />
          {groups.map((g, i) => (
            <Scatter key={g.name} name={g.name} data={g.points} fill={seriesColor(i)} fillOpacity={0.7} isAnimationActive={false} />
          ))}
        </ScatterChart>
      </ResponsiveContainer>
    </div>
  );
}

/** A grid of x by series, each cell coloured by its value. Hover a cell for its value. */
function HeatmapQuery({ chart, rows }: { chart: ChartSpec; rows: readonly Row[] }) {
  const y = chart.y?.[0] ?? "";
  const x = chart.x ?? "";
  const g = grid(rows, chart);
  const f = formatterFor(y, rows);
  const col = (c: string) => categoryText(x, isNaN(Number(c)) ? c : Number(c));
  const textOn = (v: number | null) => (v !== null && g.max !== g.min && Math.abs((v - (g.min < 0 && g.max > 0 ? 0 : g.min)) / (g.max - g.min)) > 0.55 ? "var(--primary-foreground)" : "var(--foreground)");
  const showValues = g.columns.length <= 8;
  return (
    <div className="space-y-2">
      <div className="overflow-x-auto">
        <table className="border-separate border-spacing-0.5 text-[11px]">
          <thead>
            <tr>
              <th>
                <span className="sr-only">{humanize(chart.series ?? "")}</span>
              </th>
              {g.columns.map((c) => (
                <th key={c} className="text-muted-foreground px-1 pb-1 font-normal whitespace-nowrap normal-case tracking-normal">
                  {col(c)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {g.rows.map((r) => (
              <tr key={r}>
                <th scope="row" className="text-muted-foreground max-w-40 truncate pe-2 text-end font-normal" title={r}>
                  {categoryText(chart.series ?? "", r) || r}
                </th>
                {g.columns.map((c) => {
                  const v = g.value(r, c);
                  return (
                    <td
                      key={c}
                      title={`${r} · ${col(c)}: ${v === null ? "no value" : f.full(v)}`}
                      className={cn("h-6 min-w-9 rounded-sm px-1 text-center tabular-nums", showValues ? "min-w-12" : "")}
                      style={{ background: heat(v, g.min, g.max), color: textOn(v) }}
                    >
                      {showValues && v !== null ? f.short(v) : null}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="text-muted-foreground flex items-center gap-2 text-[11px]">
        {humanize(y)}
        <span className="tabular-nums">{f.short(g.min)}</span>
        <span className="h-2 w-28 rounded-full" style={{ background: `linear-gradient(to right, ${heat(g.min, g.min, g.max)}, ${heat(g.max, g.min, g.max)})` }} />
        <span className="tabular-nums">{f.short(g.max)}</span>
      </div>
    </div>
  );
}

/** A small line per series value, on one shared scale, so many lines compare without a tangle. */
function MultiplesQuery({ chart, rows, wide }: { chart: ChartSpec; rows: readonly Row[]; wide: boolean }) {
  const x = chart.x ?? "";
  const y = chart.y?.[0] ?? "";
  const { facets: split, domain } = facets(rows, chart);
  const f = formatterFor(y, rows);
  return (
    <div className={cn("grid gap-2", wide ? "grid-cols-[repeat(auto-fill,minmax(220px,1fr))]" : "grid-cols-2")}>
      {split.map((facet) => (
        <div key={facet.name} className="rounded-lg border p-1.5">
          <div className="truncate px-1 text-[11.5px] font-medium" title={facet.name}>
            {categoryText(chart.series ?? "", facet.name) || facet.name}
          </div>
          <ResponsiveContainer width="100%" height={wide ? 120 : 90}>
            <AreaChart data={facet.rows} margin={{ top: 6, right: 4, bottom: 0, left: 0 }}>
              <XAxis dataKey={x} {...AXIS} tickFormatter={(v: unknown) => categoryText(x, v)} minTickGap={18} hide={!wide} />
              <YAxis {...AXIS} axisLine={false} domain={domain} tickFormatter={(v: number) => f.short(v)} width={36} />
              <Tooltip
                content={(p) => (
                  <ChartTooltip
                    active={p.active}
                    payload={p.payload as readonly TooltipItem[] | undefined}
                    label={p.label}
                    labelFormatter={(l) => categoryText(x, l, true)}
                    valueFormatter={(v) => (typeof v === "number" ? f.full(v) : String(v))}
                  />
                )}
              />
              <Area type="monotone" dataKey={y} name={facet.name} stroke="var(--chart-1)" strokeWidth={1.75} fill="var(--chart-1)" fillOpacity={0.12} isAnimationActive={false} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      ))}
    </div>
  );
}

/** A single row's values as headline numbers. */
function Tiles({ row, rows }: { row: Row; rows: readonly Row[] }) {
  return (
    <div className="grid grid-cols-[repeat(auto-fit,minmax(130px,1fr))] gap-px overflow-hidden rounded-lg border bg-[var(--line)]">
      {Object.entries(row).map(([k, v]) => (
        <div key={k} className="bg-card px-3 py-2.5">
          <div className="text-muted-foreground truncate text-[10.5px] font-semibold tracking-[0.05em] uppercase" title={humanize(k)}>
            {humanize(k)}
          </div>
          <div className="mt-0.5 truncate text-[17px] font-semibold tracking-tight tabular-nums" title={text(v)}>
            {typeof v === "number" ? formatterFor(k, rows).full(v) : categoryText(k, v, true) || "–"}
          </div>
        </div>
      ))}
    </div>
  );
}

const STEP_COLOR: Record<WaterfallStep["kind"], string> = { total: "var(--chart-2)", up: "var(--chart-1)", down: "var(--chart-8)" };
const STEP_LABEL_CHARS = 24;

/** A running total from one total to another: the steps float between them, red where they add and blue where they
 * remove, each labelled with its signed value; the totals sit on the axis floor (which needn't be 0). */
export function WaterfallQuery({ chart, rows }: { chart: ChartSpec; rows: readonly Row[] }) {
  const { steps, domain } = waterfall(rows, chart);
  const fmt = formatterFor(chart.y?.[0], rows);
  const signed = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${fmt.full(Math.abs(v))}`;
  const data = steps.map((s) => ({
    ...s,
    name: s.label.length > STEP_LABEL_CHARS ? `${s.label.slice(0, STEP_LABEL_CHARS - 1)}…` : s.label,
    text: s.kind === "total" ? fmt.full(s.value) : signed(s.value),
  }));
  if (!data.length) return null;
  const width = Math.min(170, 14 + 6.2 * Math.max(...data.map((d) => d.name.length)));
  return (
    <div className="space-y-2">
      <Legend
        items={[
          { label: "Adds orders", color: STEP_COLOR.up, kind: "square" },
          { label: "Removes orders", color: STEP_COLOR.down, kind: "square" },
          { label: "Total", color: STEP_COLOR.total, kind: "square" },
        ]}
      />
      <ResponsiveContainer width="100%" height={Math.max(140, data.length * BAR_ROW + 36)}>
        <ComposedChart data={data} layout="vertical" margin={{ top: 4, right: 58, bottom: 0, left: 0 }}>
          <CartesianGrid {...GRID} vertical horizontal={false} />
          <YAxis type="category" dataKey="name" {...AXIS} axisLine={false} width={width} interval={0} />
          <XAxis type="number" {...AXIS} domain={domain} allowDataOverflow tickFormatter={(v: number) => fmt.short(v)} />
          <Tooltip
            cursor={{ fill: "var(--line)", fillOpacity: 0.35 }}
            content={(p) => {
              const step = (p.payload?.[0] as TooltipItem | undefined)?.payload as (typeof data)[number] | undefined;
              if (!p.active || !step) return null;
              return (
                <div className="bg-popover text-popover-foreground shadow-pop min-w-44 rounded-lg border px-3 py-2 text-xs">
                  <div className="mb-1 font-medium">{step.label}</div>
                  <div className="flex items-center gap-2">
                    <span className="size-2 shrink-0 rounded-full" style={{ background: STEP_COLOR[step.kind] }} />
                    <span className="text-muted-foreground flex-1">{step.kind === "total" ? "Total" : "Step"}</span>
                    <span className="font-medium tabular-nums">{step.text}</span>
                  </div>
                  {step.kind !== "total" && (
                    <div className="text-muted-foreground mt-1.5 border-t pt-1.5 tabular-nums">Running total {fmt.full(step.after)}</div>
                  )}
                </div>
              );
            }}
          />
          <Bar dataKey="range" name={humanize(chart.y?.[0] ?? "")} maxBarSize={22} radius={3} isAnimationActive={false}>
            {data.map((d, i) => (
              <Cell key={i} fill={STEP_COLOR[d.kind]} fillOpacity={d.kind === "total" ? 0.85 : 1} />
            ))}
            <LabelList dataKey="text" position="right" {...muted} />
          </Bar>
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

/** Any chart a table result asks for. `wide` is the full-screen view. */
export function QueryChart({ chart, rows, wide = false }: { chart: ChartSpec; rows: readonly Row[]; wide?: boolean }) {
  const height = wide ? 460 : 210;
  switch (chart.type) {
    case "tiles":
      return rows[0] ? <Tiles row={rows[0]} rows={rows} /> : null;
    case "heatmap":
      return <HeatmapQuery chart={chart} rows={rows} />;
    case "multiples":
      return <MultiplesQuery chart={chart} rows={rows} wide={wide} />;
    case "scatter":
      return <ScatterQuery chart={chart} rows={rows} height={height} />;
    case "waterfall":
      return <WaterfallQuery chart={chart} rows={rows} />;
    default:
      return <CartesianQuery chart={chart} rows={rows} height={height} />;
  }
}
