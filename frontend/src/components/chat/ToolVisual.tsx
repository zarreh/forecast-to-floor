import { AlertTriangleIcon, ChevronDownIcon } from "lucide-react";
import { useMemo, useState } from "react";

import { BarsChart } from "@/components/charts/BarsChart";
import { TimeChart } from "@/components/charts/TimeChart";
import { CostBars } from "@/components/staffing/CostBars";
import { WhatIfResultView } from "@/components/staffing/WhatIfResultView";
import { cell, eur, humanize, int, pct, pctAxis, splitSetup } from "@/lib/format";
import { holidaysFromRows } from "@/lib/holidays";
import { familyColor, familyLabel, familyOf, seriesColor } from "@/lib/palette";
import { useHolidays } from "@/lib/queries";
import { cn } from "@/lib/utils";

import type { Row, Visual } from "./toolVisual";

const PAGE = 10;

/** Cell text for the chat tables: setup labels without their round, families by name, the rest by column. */
function display(c: string, v: Row[string] | undefined): string {
  if (c === "model_type" && typeof v === "string") return familyLabel(v);
  if (c === "setup" && typeof v === "string") return splitSetup(v).name;
  return cell(c, v);
}

export function MiniTable({ rows, columns: all, total }: { rows: readonly Row[]; columns: readonly string[]; total?: number }) {
  const [shown, setShown] = useState(PAGE);
  const visible = rows.slice(0, shown);
  // Columns with one value across rows (e.g. split = tuning) move to a footnote to save width.
  const constant = rows.length > 1 ? all.filter((c) => rows.every((r) => r[c] === rows[0]?.[c])) : [];
  const columns = all.filter((c) => !constant.includes(c));
  const numeric = (c: string) => rows.some((r) => typeof r[c] === "number");
  return (
    <div>
      <div className="overflow-x-auto">
        <table className="w-full text-[12px]">
          <thead>
            <tr className="text-muted-foreground border-b">
              {columns.map((c) => (
                <th key={c} className={cn("px-2.5 py-1.5 font-medium whitespace-nowrap", numeric(c) ? "text-right" : "text-left")}>
                  {humanize(c)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {visible.map((r, i) => (
              <tr key={i} className="border-b last:border-0">
                {columns.map((c) => (
                  <td
                    key={c}
                    className={cn("px-2.5 py-1.5 whitespace-nowrap", typeof r[c] === "number" ? "text-right tabular-nums" : "text-left")}
                  >
                    <span title={c === "setup" ? String(r[c]) : undefined}>{display(c, r[c])}</span>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {constant.length > 0 && (
        <p className="text-muted-foreground border-t px-2.5 py-1.5 text-[11px]">
          {constant.map((c) => `${humanize(c)}: ${display(c, rows[0]?.[c] ?? null)}`).join(" · ")}
        </p>
      )}
      {(rows.length > shown || (total ?? rows.length) > rows.length) && (
        <div className="text-muted-foreground flex items-center justify-between border-t px-2.5 py-1.5 text-[11px]">
          <span>
            {Math.min(shown, rows.length)} of {int(total ?? rows.length)} rows
          </span>
          {rows.length > shown && (
            <button
              type="button"
              onClick={() => setShown((s) => s + PAGE * 2)}
              className="text-brand inline-flex cursor-pointer items-center gap-1 font-medium"
            >
              Show more <ChevronDownIcon className="size-3.5" />
            </button>
          )}
        </div>
      )}
    </div>
  );
}

function Body({ visual }: { visual: Visual }) {
  switch (visual.type) {
    case "error":
      return null;
    case "table":
      return visual.rows.length ? (
        <MiniTable rows={visual.rows} columns={visual.columns} total={visual.total} />
      ) : (
        <p className="text-muted-foreground px-3 py-3 text-[12px]">No rows.</p>
      );
    case "line":
      return <LineBody visual={visual} />;
    case "bars": {
      const fmt = visual.format === "pct" ? (v: number) => pct(v, visual.horizontal ? 1 : 2) : (v: number) => int(v);
      const single = visual.series.length === 1;
      return (
        <div className="px-2 pt-2 pb-1">
          <BarsChart
            height={visual.horizontal ? Math.max(140, visual.rows.length * 22 + 30) : 200}
            data={visual.rows}
            category={visual.category}
            layout={visual.horizontal ? "horizontal-bars" : "vertical-bars"}
            series={visual.series.map((s, i) => ({ key: s.key, label: s.label, color: single ? "var(--chart-1)" : familyColorOrSeries(s.key, i) }))}
            valueFormatter={fmt}
            axisFormatter={visual.format === "pct" ? pctAxis : undefined}
            categoryWidth={visual.horizontal ? 130 : undefined}
          />
        </div>
      );
    }
    case "staffing": {
      const all = visual.evaluations.filter((e) => e.warehouse === "ALL" || visual.evaluations.every((x) => x.warehouse === e.warehouse));
      const rows = (all.length ? all : visual.evaluations).map((e) => ({
        label: `${humanize(e.kind)} · ${e.demand_set}`,
        roster: e.roster_cost,
        overtime: e.overtime_cost,
        temp: e.temp_cost,
        unmet: e.unmet_cost,
      }));
      return (
        <div className="space-y-3 px-3 py-3">
          {visual.plans.length > 0 && (
            <div className="grid grid-cols-2 gap-2">
              {visual.plans.map((p) => (
                <div key={p.plan_id} className="rounded-lg border px-3 py-2">
                  <div className="text-muted-foreground text-[11px] font-medium">{humanize(p.kind)}</div>
                  <div className="text-[15px] font-semibold tabular-nums">{eur(p.expected_cost, { compact: true })}</div>
                  <div className="text-muted-foreground text-[11px]">{int(p.headcount)} workers</div>
                </div>
              ))}
            </div>
          )}
          {rows.length > 0 && <CostBars rows={rows} height={Math.max(130, rows.length * 34 + 50)} />}
        </div>
      );
    }
    case "what_if":
      return (
        <div className="px-3 py-3">
          <WhatIfResultView result={visual.result} compact />
        </div>
      );
  }
}

function LineBody({ visual }: { visual: Extract<Visual, { type: "line" }> }) {
  const isForecast = !!visual.band;
  const xs = visual.rows.map((r) => String(r[visual.x] ?? "")).filter((v) => /^\d{4}-\d{2}-\d{2}/.test(v)).sort();
  const own = useMemo(() => (visual.holidayKey ? holidaysFromRows(visual.rows, visual.x, visual.holidayKey) : []), [visual]);
  const looked = useHolidays(visual.warehouse, xs[0], xs[xs.length - 1], !visual.holidayKey && !!visual.warehouse && xs.length > 0);
  return (
    <div className="px-2 pt-2 pb-1">
      <TimeChart
        height={190}
        data={visual.rows}
        x={visual.x}
        series={visual.series.map((s, i) => ({
          key: s.key,
          label: s.label,
          color:
            visual.actualFirst && i === 0
              ? "var(--chart-actual)"
              : isForecast
                ? "var(--chart-forecast)"
                : visual.actualFirst
                  ? familyColorOrSeries(s.key, i - 1)
                  : seriesColor(i),
          width: visual.actualFirst && i === 0 ? 1.5 : 1.75,
        }))}
        band={visual.band ? { ...visual.band, label: "80% interval" } : undefined}
        holidays={visual.holidayKey ? own : looked}
      />
    </div>
  );
}

function familyColorOrSeries(key: string, i: number): string {
  const f = familyOf(key);
  return f === "other" ? seriesColor(i) : familyColor(f);
}

/** A tool result rendered inline in an answer. */
export function ToolVisual({ visual }: { visual: Visual }) {
  if (visual.type === "error") {
    return (
      <div className="bg-subtle text-muted-foreground flex items-start gap-2 rounded-lg border px-3 py-2 text-[12.5px]">
        <AlertTriangleIcon className="text-warning mt-0.5 size-3.5 shrink-0" />
        <span>
          <span className="text-foreground font-medium">{visual.title}:</span> {visual.message}
        </span>
      </div>
    );
  }
  const subtitle = "subtitle" in visual ? visual.subtitle : visual.type === "table" ? visual.note : undefined;
  return (
    <figure className="bg-card animate-fade-in-up overflow-hidden rounded-lg border">
      <figcaption className="bg-subtle flex items-baseline justify-between gap-2 border-b px-3 py-1.5">
        <span className="truncate text-[12px] font-semibold">{visual.title}</span>
        {subtitle && <span className="text-muted-foreground truncate text-[11px]">{subtitle}</span>}
      </figcaption>
      <Body visual={visual} />
    </figure>
  );
}
