import { AlertTriangleIcon, CheckIcon, ChevronDownIcon, CodeIcon, CopyIcon, Maximize2Icon, TableIcon, XIcon } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";

import { BarsChart } from "@/components/charts/BarsChart";
import { QueryChart } from "@/components/charts/QueryChart";
import { TimeChart } from "@/components/charts/TimeChart";
import { CostBars } from "@/components/staffing/CostBars";
import { WhatIfResultView } from "@/components/staffing/WhatIfResultView";
import { cell, eur, humanize, int, pct, pctAxis, splitSetup } from "@/lib/format";
import { holidaysFromRows } from "@/lib/holidays";
import { familyColor, familyLabel, familyOf, seriesColor } from "@/lib/palette";
import { useHolidays } from "@/lib/queries";
import { cn } from "@/lib/utils";

import { categoryText, formatterFor, tableMode } from "./queryChart";
import type { Row, Visual } from "./toolVisual";

const PAGE = 10;

/** Cell text for the chat tables: setup labels without their round, families by name, the rest by column. */
function display(c: string, v: Row[string] | undefined): string {
  if (c === "model_type" && typeof v === "string") return familyLabel(v);
  if (c === "setup" && typeof v === "string") return splitSetup(v).name;
  return cell(c, v);
}

export function MiniTable({
  rows,
  columns: all,
  total,
  format = display,
}: {
  rows: readonly Row[];
  columns: readonly string[];
  total?: number;
  format?: (column: string, value: Row[string] | undefined) => string;
}) {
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
                    <span title={c === "setup" ? String(r[c]) : undefined}>{format(c, r[c])}</span>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {constant.length > 0 && (
        <p className="text-muted-foreground border-t px-2.5 py-1.5 text-[11px]">
          {constant.map((c) => `${humanize(c)}: ${format(c, rows[0]?.[c] ?? null)}`).join(" · ")}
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
    case "query":
      return <QueryBody visual={visual} />;
  }
}

type QueryVisual = Extract<Visual, { type: "query" }>;

/** Cells of a charted result in the chart's units: shares as %, money in EUR, weekdays and months by name. */
function queryCell(rows: readonly Row[]) {
  return (c: string, v: Row[string] | undefined) =>
    typeof v === "number" && !/^(dow|isodow|day_of_week|weekday|month|year)$/.test(c) ? formatterFor(c, rows).full(v) : categoryText(c, v, true) || display(c, v);
}

function QueryTable({ visual }: { visual: QueryVisual }) {
  return <MiniTable rows={visual.rows} columns={visual.columns} total={visual.total} format={queryCell(visual.rows)} />;
}

/** The SQL behind an ad-hoc result, folded, with a copy button. */
function Sql({ sql }: { sql: string }) {
  const [copied, setCopied] = useState(false);
  const copy = () => {
    void navigator.clipboard?.writeText(sql).then(() => {
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1500);
    });
  };
  return (
    <details className="group/sql border-t px-3 py-1.5 text-[11.5px]">
      <summary className="text-muted-foreground hover:text-foreground inline-flex cursor-pointer list-none items-center gap-1 [&::-webkit-details-marker]:hidden">
        <CodeIcon className="size-3.5" />
        SQL
        <ChevronDownIcon className="size-3.5 transition-transform group-open/sql:rotate-180" />
      </summary>
      <div className="relative mt-1.5">
        <pre className="bg-subtle overflow-x-auto rounded-md border p-2.5 pe-9 font-mono text-[11px] leading-relaxed whitespace-pre-wrap">{sql}</pre>
        <button
          type="button"
          onClick={copy}
          aria-label={copied ? "Copied" : "Copy the query"}
          title={copied ? "Copied" : "Copy the query"}
          className="text-muted-foreground hover:text-foreground bg-card absolute end-1.5 top-1.5 grid size-7 cursor-pointer place-items-center rounded-md border"
        >
          {copied ? <CheckIcon className="size-3.5" /> : <CopyIcon className="size-3.5" />}
        </button>
      </div>
    </details>
  );
}

/** A charted result: the chart, then its rows when short (behind a toggle when long), then its SQL. */
function QueryBody({ visual }: { visual: QueryVisual }) {
  const [open, setOpen] = useState(false);
  const mode = tableMode(visual.chart, visual.rows);
  return (
    <>
      <div className="px-2.5 pt-2.5 pb-2">
        <QueryChart chart={visual.chart} rows={visual.rows} />
      </div>
      {mode === "shown" && (
        <div className="border-t">
          <QueryTable visual={visual} />
        </div>
      )}
      {mode === "toggle" && (
        <>
          <button
            type="button"
            onClick={() => setOpen(!open)}
            aria-expanded={open}
            className="text-muted-foreground hover:bg-subtle hover:text-foreground flex w-full cursor-pointer items-center justify-center gap-1.5 border-t py-1.5 text-[11.5px] font-medium transition-colors"
          >
            <TableIcon className="size-3.5" />
            {open ? "Hide the rows" : `Show the ${int(visual.rows.length)} rows`}
            <ChevronDownIcon className={cn("size-3.5 transition-transform", open && "rotate-180")} />
          </button>
          {open && (
            <div className="border-t">
              <QueryTable visual={visual} />
            </div>
          )}
        </>
      )}
      {visual.sql && <Sql sql={visual.sql} />}
    </>
  );
}

/** A charted result filling the screen, its chart and its rows on tabs. */
function FullScreen({ visual, onClose }: { visual: QueryVisual; onClose: () => void }) {
  const [tab, setTab] = useState<"chart" | "table">(visual.chart.type === "tiles" ? "table" : "chart");
  const close = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    close.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  const tabClass = (active: boolean) =>
    cn("h-8 cursor-pointer rounded-md px-3 text-[12.5px] font-medium", active ? "bg-card text-foreground shadow-card" : "text-muted-foreground hover:text-foreground");
  return createPortal(
    <div className="fixed inset-0 z-[70] flex items-center justify-center p-0 md:p-6" role="dialog" aria-modal aria-label={visual.title}>
      <button type="button" aria-label="Close" tabIndex={-1} className="absolute inset-0 cursor-default bg-black/45" onClick={onClose} />
      <div className="bg-card shadow-pop animate-fade-in-up relative flex h-full w-full max-w-[1300px] flex-col overflow-hidden md:h-auto md:max-h-[90dvh] md:rounded-xl md:border">
        <header className="flex items-center gap-3 border-b px-4 py-3 pt-[max(0.75rem,env(safe-area-inset-top))]">
          <h2 className="min-w-0 flex-1 truncate text-[15px] font-semibold">{visual.title}</h2>
          <div role="tablist" aria-label="View" className="bg-subtle flex gap-0.5 rounded-lg p-0.5">
            {visual.chart.type !== "tiles" && (
              <button type="button" role="tab" aria-selected={tab === "chart"} className={tabClass(tab === "chart")} onClick={() => setTab("chart")}>
                Chart
              </button>
            )}
            <button type="button" role="tab" aria-selected={tab === "table"} className={tabClass(tab === "table")} onClick={() => setTab("table")}>
              Table ({int(visual.rows.length)})
            </button>
          </div>
          <button ref={close} type="button" aria-label="Close" onClick={onClose} className="text-muted-foreground hover:bg-accent hover:text-foreground grid size-9 cursor-pointer place-items-center rounded-md">
            <XIcon className="size-4" />
          </button>
        </header>
        <div className="min-h-0 flex-1 overflow-auto p-4">
          {tab === "chart" ? (
            <QueryChart chart={visual.chart} rows={visual.rows} wide />
          ) : (
            <div className="rounded-lg border">
              <QueryTable visual={visual} />
            </div>
          )}
          {visual.sql && (
            <div className="mt-3 rounded-lg border">
              <Sql sql={visual.sql} />
            </div>
          )}
        </div>
      </div>
    </div>,
    document.body,
  );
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
  return <VisualCard visual={visual} />;
}

function VisualCard({ visual }: { visual: Exclude<Visual, { type: "error" }> }) {
  const [full, setFull] = useState(false);
  const subtitle = "subtitle" in visual ? visual.subtitle : visual.type === "table" || visual.type === "query" ? visual.note : undefined;
  return (
    <figure className="bg-card animate-fade-in-up overflow-hidden rounded-lg border">
      <figcaption className="bg-subtle flex items-center justify-between gap-2 border-b px-3 py-1.5">
        <span className="min-w-0 truncate text-[12px] font-semibold">{visual.title}</span>
        <span className="flex min-w-0 items-center gap-1.5">
          {subtitle && <span className="text-muted-foreground truncate text-[11px]">{subtitle}</span>}
          {visual.type === "query" && (
            <button
              type="button"
              onClick={() => setFull(true)}
              aria-label={`Expand: ${visual.title}`}
              title="Full screen"
              className="text-muted-foreground hover:bg-accent hover:text-foreground -me-1.5 grid size-7 shrink-0 cursor-pointer place-items-center rounded-md"
            >
              <Maximize2Icon className="size-3.5" />
            </button>
          )}
        </span>
      </figcaption>
      <Body visual={visual} />
      {full && visual.type === "query" && <FullScreen visual={visual} onClose={() => setFull(false)} />}
    </figure>
  );
}
