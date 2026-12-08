import {
  AlertTriangleIcon,
  CalendarDaysIcon,
  FlaskConicalIcon,
  GaugeIcon,
  InfoIcon,
  Loader2Icon,
  PlayIcon,
  RotateCcwIcon,
  ShieldCheckIcon,
  SlidersHorizontalIcon,
  UsersIcon,
  WalletIcon,
} from "lucide-react";
import { useMemo, useState } from "react";

import { DailyHoursChart, type DailyHours } from "@/components/charts/DailyHoursChart";
import { AskButton } from "@/components/chat/AskButton";
import { rosterPrompt, whatIfPrompt } from "@/components/chat/askPrompts";
import { promptText } from "@/components/chat/followUps";
import { useAnalystView } from "@/components/chat/runtime";
import { PageContainer } from "@/components/page";
import { CostBars, type CostRow } from "@/components/staffing/CostBars";
import { WhatIfResultView } from "@/components/staffing/WhatIfResultView";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Chips, Segmented, Select, Slider } from "@/components/ui/controls";
import { Kpi } from "@/components/ui/kpi";
import { ChartSkeleton, TableSkeleton } from "@/components/ui/skeleton";
import { Callout, EmptyState, ErrorState } from "@/components/ui/states";
import {
  api,
  ApiError,
  type DailyRow,
  errorMessage,
  type Plan,
  type PlanEvaluation,
  type PlanKind,
  type RosterRow,
  type Shift,
  type WhatIfRequest,
  type WhatIfResult,
} from "@/lib/api";
import { date, eur, humanize, int, pct, signedEur, signedInt, signedPct } from "@/lib/format";
import { useDaily, useEvaluations, useHolidays, usePlans, useRoster, useWarehouses } from "@/lib/queries";
import { cn } from "@/lib/utils";

const SHIFTS: Shift[] = ["early", "late", "night"];
const DAYS = ["mo", "tu", "we", "th", "fr", "sa", "su"] as const;
const DAY_LABEL: Record<string, string> = { mo: "M", tu: "T", we: "W", th: "T", fr: "F", sa: "S", su: "S" };

/** 'off_sasu' → the days off ['sa', 'su']. */
export function offDays(pattern: string): string[] {
  const body = pattern.startsWith("off_") ? pattern.slice(4) : pattern;
  const out: string[] = [];
  for (let i = 0; i + 1 < body.length; i += 2) {
    const d = body.slice(i, i + 2);
    if ((DAYS as readonly string[]).includes(d)) out.push(d);
  }
  return out;
}

function Week({ pattern }: { pattern: string }) {
  const off = offDays(pattern);
  return (
    <span className="inline-flex gap-0.5" aria-label={`Off: ${off.join(", ") || "none"}`}>
      {DAYS.map((d) => (
        <span
          key={d}
          className={cn(
            "grid size-4 place-items-center rounded-[3px] text-[9px] font-semibold",
            off.includes(d) ? "bg-muted text-muted-foreground" : "bg-primary/15 text-brand",
          )}
        >
          {DAY_LABEL[d]}
        </span>
      ))}
    </span>
  );
}

function evalFor(evals: readonly PlanEvaluation[], kind: PlanKind, set: string) {
  return evals.find((e) => e.kind === kind && e.demand_set === set && e.warehouse === "ALL");
}

const tone = (d: number | undefined, lowerIsBetter = true) =>
  d === undefined || d === 0 ? "neutral" : (d < 0) === lowerIsBetter ? "good" : "bad";

function PlanKpis({ plans, evals }: { plans: Plan[]; evals: PlanEvaluation[] }) {
  const det = plans.find((p) => p.kind === "deterministic");
  const sto = plans.find((p) => p.kind === "stochastic");
  const dO = evalFor(evals, "deterministic", "oos");
  const sO = evalFor(evals, "stochastic", "oos");
  const dA = evalFor(evals, "deterministic", "actual");
  const sA = evalFor(evals, "stochastic", "actual");
  const diff = (a?: number | null, b?: number | null) => (a != null && b != null ? a - b : undefined);
  const rel = (a?: number | null, b?: number | null) => (a != null && b ? a / b - 1 : undefined);
  return (
    <div className="grid grid-cols-[repeat(auto-fit,minmax(190px,1fr))] gap-3">
      <Kpi
        icon={UsersIcon}
        label="Headcount"
        value={int(sto?.headcount)}
        sub={`Deterministic ${int(det?.headcount)}`}
        delta={signedInt(diff(sto?.headcount, det?.headcount))}
      />
      <Kpi
        icon={WalletIcon}
        label="Expected cost (out-of-sample)"
        value={eur(sO?.total_cost ?? sto?.expected_cost, { compact: true })}
        sub={`Deterministic ${eur(dO?.total_cost ?? det?.expected_cost, { compact: true })}`}
        delta={signedPct(rel(sO?.total_cost, dO?.total_cost))}
        deltaTone={tone(diff(sO?.total_cost, dO?.total_cost))}
      />
      <Kpi
        icon={AlertTriangleIcon}
        label="P90 cost (bad scenarios)"
        value={eur(sO?.total_cost_p90, { compact: true })}
        sub={`Deterministic ${eur(dO?.total_cost_p90, { compact: true })}`}
        delta={signedPct(rel(sO?.total_cost_p90, dO?.total_cost_p90))}
        deltaTone={tone(diff(sO?.total_cost_p90, dO?.total_cost_p90))}
      />
      <Kpi
        icon={ShieldCheckIcon}
        label="Service level"
        value={pct(sO?.service_level, 1)}
        sub={`Deterministic ${pct(dO?.service_level, 1)}`}
        delta={diff(sO?.service_level, dO?.service_level) !== undefined ? `${signedPct(diff(sO?.service_level, dO?.service_level), 1).replace("%", " pp")}` : undefined}
        deltaTone={tone(diff(sO?.service_level, dO?.service_level), false)}
      />
      <Kpi
        icon={GaugeIcon}
        label="Realized cost (actual demand)"
        value={eur(sA?.total_cost, { compact: true })}
        pending={!sA ? "Needs test-period actuals" : undefined}
        sub={sA ? `Deterministic ${eur(dA?.total_cost, { compact: true })}` : undefined}
        delta={sA ? signedEur(diff(sA.total_cost, dA?.total_cost), { compact: true }) : undefined}
        deltaTone={tone(diff(sA?.total_cost, dA?.total_cost))}
      />
    </div>
  );
}

function aggregateDaily(rows: readonly DailyRow[], shift: Shift | "all"): DailyHours[] {
  const m = new Map<string, DailyHours>();
  for (const r of rows) {
    if (shift !== "all" && r.shift !== shift) continue;
    const d = m.get(r.date) ?? { date: r.date, required: 0, rostered: 0, overtime: 0, temp: 0, unmet: 0 };
    d.required += r.required;
    d.rostered += r.rostered;
    d.overtime += r.overtime;
    d.temp += r.temp;
    d.unmet += r.unmet;
    m.set(r.date, d);
  }
  return [...m.values()].sort((a, b) => a.date.localeCompare(b.date));
}

function RosterHeatmap({ rows }: { rows: readonly RosterRow[] }) {
  const patterns = [...new Set(rows.map((r) => r.pattern))];
  const byKey = new Map(rows.map((r) => [`${r.pattern}|${r.shift}`, r.workers]));
  const max = Math.max(1, ...rows.map((r) => r.workers));
  const totals = Object.fromEntries(SHIFTS.map((s) => [s, rows.filter((r) => r.shift === s).reduce((a, r) => a + r.workers, 0)]));
  patterns.sort((a, b) => SHIFTS.reduce((t, s) => t + (byKey.get(`${b}|${s}`) ?? 0), 0) - SHIFTS.reduce((t, s) => t + (byKey.get(`${a}|${s}`) ?? 0), 0));
  return (
    <div className="max-h-[420px] overflow-auto rounded-lg border">
      <table className="w-full text-[13px]">
        <thead className="bg-subtle text-muted-foreground sticky top-0 z-10 text-[12px] [--sticky-bg:var(--subtle)]">
          <tr className="border-b">
            <th className="sticky-col px-3 py-2 text-left font-medium">Pattern (days worked)</th>
            {SHIFTS.map((s) => (
              <th key={s} className="px-3 py-2 text-center font-medium">
                {humanize(s)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {patterns.map((p) => (
            <tr key={p} className="border-b last:border-0">
              <td className="sticky-col px-3 py-1.5">
                <div className="flex items-center gap-2.5">
                  <Week pattern={p} />
                  <span className="text-muted-foreground font-mono text-[11px]">{p}</span>
                </div>
              </td>
              {SHIFTS.map((s) => {
                const w = byKey.get(`${p}|${s}`) ?? 0;
                return (
                  <td key={s} className="px-1.5 py-1">
                    <div
                      className={cn("rounded-md py-1 text-center text-[12px] font-semibold tabular-nums", w === 0 && "text-muted-foreground/50 font-normal")}
                      style={w ? { background: `color-mix(in srgb, var(--primary) ${Math.round(10 + (w / max) * 82)}%, var(--surface))`, color: w / max > 0.5 ? "var(--primary-foreground)" : "var(--foreground)" } : undefined}
                    >
                      {w || "·"}
                    </div>
                  </td>
                );
              })}
            </tr>
          ))}
          <tr className="bg-subtle font-semibold [--row-bg:var(--subtle)]">
            <td className="sticky-col px-3 py-2">Total workers</td>
            {SHIFTS.map((s) => (
              <td key={s} className="px-3 py-2 text-center tabular-nums">
                {totals[s]}
              </td>
            ))}
          </tr>
        </tbody>
      </table>
    </div>
  );
}

function PlanDetail({ plans }: { plans: Plan[] }) {
  const wh = useWarehouses();
  const [kind, setKind] = useState<PlanKind>("stochastic");
  const [warehouse, setWarehouse] = useState<string | null>(null);
  const [shift, setShift] = useState<Shift | "all">("all");
  const plan = plans.find((p) => p.kind === kind) ?? plans[0];
  const current = warehouse ?? wh.data?.[0]?.warehouse ?? "Prague_1";
  const daily = useDaily(plan?.plan_id, current);
  const roster = useRoster(plan?.plan_id);
  const holidays = useHolidays(current, daily.data?.[0]?.date, daily.data?.[daily.data.length - 1]?.date);
  const days = useMemo(() => aggregateDaily(daily.data ?? [], shift), [daily.data, shift]);
  const rosterRows = useMemo(
    () => (roster.data ?? []).filter((r) => r.warehouse === current && (shift === "all" || r.shift === shift)),
    [roster.data, current, shift],
  );
  useAnalystView("Staffing", { plan: kind, warehouse: current, shift: shift === "all" ? "all shifts" : shift }, "plan detail");
  const sums = days.reduce(
    (a, d) => ({ req: a.req + d.required, ot: a.ot + d.overtime, temp: a.temp + d.temp, unmet: a.unmet + d.unmet }),
    { req: 0, ot: 0, temp: 0, unmet: 0 },
  );

  return (
    <Card>
      <CardHeader
        icon={<CalendarDaysIcon />}
        title="Plan detail"
        description="Daily hours by source against required hours (from the point forecast), and the weekly roster behind them."
        actions={
          <>
            <Segmented<PlanKind>
              label="Plan"
              size="sm"
              value={kind}
              onChange={setKind}
              options={[
                { value: "deterministic", label: "Deterministic" },
                { value: "stochastic", label: "Stochastic" },
              ]}
            />
            <Select label="Warehouse" hideLabel value={current} onChange={setWarehouse} options={(wh.data ?? []).map((w) => ({ value: w.warehouse, label: w.warehouse }))} />
            <Segmented<Shift | "all">
              label="Shift"
              size="sm"
              value={shift}
              onChange={setShift}
              options={[{ value: "all", label: "All shifts" }, ...SHIFTS.map((s) => ({ value: s, label: humanize(s) }))]}
            />
            <AskButton prompt={rosterPrompt(kind, current)} />
          </>
        }
      />
      <CardBody className="space-y-6">
        {daily.error ? (
          <ErrorState error={daily.error} />
        ) : daily.loading ? (
          <ChartSkeleton height={300} />
        ) : days.length === 0 ? (
          <EmptyState icon={CalendarDaysIcon} title="No daily plan rows for this warehouse" />
        ) : (
          <>
            <div className="text-muted-foreground flex flex-wrap gap-x-6 gap-y-1 text-[12.5px]">
              <span>
                Required <b className="text-foreground tabular-nums">{int(sums.req)} h</b>
              </span>
              <span>
                Overtime <b className="text-foreground tabular-nums">{int(sums.ot)} h</b>
              </span>
              <span>
                Temps <b className="text-foreground tabular-nums">{int(sums.temp)} h</b>
              </span>
              <span>
                Unmet <b className={cn("tabular-nums", sums.unmet > 0 ? "text-danger" : "text-foreground")}>{int(sums.unmet)} h</b>
              </span>
            </div>
            <DailyHoursChart data={days} holidays={holidays} />
          </>
        )}
        <div className="space-y-2">
          <h4 className="text-[13px] font-semibold">
            Weekly roster · {current} · {humanize(kind)}
          </h4>
          {roster.error ? (
            <ErrorState error={roster.error} />
          ) : roster.loading ? (
            <TableSkeleton rows={5} />
          ) : rosterRows.length === 0 ? (
            <EmptyState icon={UsersIcon} title="No roster rows" />
          ) : (
            <RosterHeatmap rows={rosterRows} />
          )}
        </div>
      </CardBody>
    </Card>
  );
}

interface Param {
  key: Exclude<keyof WhatIfRequest, "warehouses">;
  label: string;
  min: number;
  max: number;
  step: number;
  def: number;
  /** Nullable overrides send null when left at the default (the server's configured value). */
  nullable?: boolean;
  format: (v: number) => string;
  hint?: string;
}

const x = (v: number) => `${v.toFixed(2)}×`;
const PARAMS: Param[] = [
  { key: "demand_multiplier", label: "Demand", min: 0.7, max: 1.5, step: 0.05, def: 1, format: x, hint: "scales forecast orders" },
  { key: "minutes_per_order_multiplier", label: "Minutes per order", min: 0.7, max: 1.3, step: 0.05, def: 1, format: x, hint: "< 1 = faster picking" },
  { key: "wage_multiplier", label: "Wages", min: 0.8, max: 1.5, step: 0.05, def: 1, format: x },
  { key: "overtime_premium", label: "Overtime premium", min: 1, max: 2.5, step: 0.05, def: 1.35, nullable: true, format: x, hint: "× base wage" },
  { key: "temp_premium", label: "Temp premium", min: 1, max: 3, step: 0.05, def: 1.6, nullable: true, format: x, hint: "× base wage" },
  { key: "max_overtime_hours", label: "Max overtime / shift", min: 0, max: 4, step: 0.5, def: 2, nullable: true, format: (v) => `${v.toFixed(1)} h` },
  { key: "temp_capacity_multiplier", label: "Temp capacity", min: 0, max: 3, step: 0.1, def: 1, format: x, hint: "agency pool size" },
];
const DEFAULTS = Object.fromEntries(PARAMS.map((p) => [p.key, p.def])) as Record<Param["key"], number>;

function WhatIf() {
  const wh = useWarehouses();
  const [warehouses, setWarehouses] = useState<string[]>(["Prague_1"]);
  const [values, setValues] = useState(DEFAULTS);
  const [result, setResult] = useState<WhatIfResult | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [running, setRunning] = useState(false);
  const changed = PARAMS.filter((p) => Math.abs(values[p.key] - p.def) > 1e-9);
  const question = whatIfPrompt(warehouses, changed.map((p) => ({ key: p.key, value: values[p.key] })));

  const run = async () => {
    setRunning(true);
    setError(null);
    const body = Object.fromEntries(
      PARAMS.map((p) => [p.key, p.nullable && Math.abs(values[p.key] - p.def) < 1e-9 ? null : values[p.key]]),
    ) as Omit<WhatIfRequest, "warehouses">;
    try {
      setResult(await api.whatIf({ warehouses, ...body }));
    } catch (e) {
      setError(e);
    } finally {
      setRunning(false);
    }
  };

  const status = error instanceof ApiError ? error.status : undefined;

  return (
    <Card>
      <CardHeader
        icon={<SlidersHorizontalIcon />}
        title="What-if re-plan"
        description="Change bounded assumptions and re-solve the (deterministic) plan for the test period, against the baseline plan from the same forecast."
        actions={<AskButton prompt={question} label="Ask AI to run it" />}
      />
      <CardBody>
        <div className="grid gap-6 @5xl/main:grid-cols-[minmax(0,380px)_minmax(0,1fr)]">
          <div className="space-y-5">
            <div className="space-y-2">
              <p className="text-[13px] font-medium">Warehouses</p>
              <Chips
                label="Warehouses"
                values={warehouses}
                onChange={setWarehouses}
                options={(wh.data ?? []).map((w) => ({ value: w.warehouse, label: w.warehouse.replace("_", " ") }))}
              />
            </div>
            <div className="space-y-4">
              {PARAMS.map((p) => (
                <Slider
                  key={p.key}
                  label={p.label}
                  value={values[p.key]}
                  onChange={(v) => setValues((s) => ({ ...s, [p.key]: v }))}
                  min={p.min}
                  max={p.max}
                  step={p.step}
                  defaultValue={p.def}
                  format={p.format}
                  hint={p.hint}
                />
              ))}
            </div>
            <div className="flex items-center gap-2">
              <Button onClick={run} disabled={running || warehouses.length === 0}>
                {running ? <Loader2Icon className="animate-spin" /> : <PlayIcon />}
                {running ? "Solving…" : "Run what-if"}
              </Button>
              <Button variant="ghost" onClick={() => setValues(DEFAULTS)} disabled={running || changed.length === 0}>
                <RotateCcwIcon /> Reset
              </Button>
              <span className="text-muted-foreground ms-auto text-[12px]">
                {changed.length ? `${changed.length} changed` : "All defaults"}
              </span>
            </div>
          </div>
          <div className="min-w-0">
            {error ? (
              <Callout icon={AlertTriangleIcon} tone="warning">
                <p className="font-medium">
                  {status === 409 ? "No final forecast to plan from yet" : status === 429 ? "Too many what-if runs" : status === 422 ? "Those inputs were rejected" : "The what-if failed"}
                </p>
                <p className="text-muted-foreground mt-0.5">
                  {status === 409
                    ? "The what-if re-plans from the final test-period forecast, which hasn't been produced yet."
                    : errorMessage(error)}
                </p>
              </Callout>
            ) : running ? (
              <div className="space-y-3">
                <div className="text-muted-foreground flex items-center gap-2 text-[13px]">
                  <Loader2Icon className="text-brand size-4 animate-spin" /> Solving baseline and scenario MILPs (a few seconds per warehouse)…
                </div>
                <ChartSkeleton height={240} />
              </div>
            ) : result ? (
              <div className="space-y-3">
                <p className="text-muted-foreground text-[12.5px]">
                  {result.request.warehouses?.join(", ")} · {date(result.period[0])} – {date(result.period[1])}
                </p>
                <WhatIfResultView result={result} />
              </div>
            ) : (
              <EmptyState icon={FlaskConicalIcon} title="Set a scenario and run it" className="h-full">
                For example: demand +10% in Prague_1, or temps capped at half the agency pool. Each run solves two MILPs
                in a few seconds.
              </EmptyState>
            )}
          </div>
        </div>
      </CardBody>
    </Card>
  );
}

export function StaffingPage() {
  useAnalystView("Staffing");
  const plans = usePlans();
  const evals = useEvaluations();
  const has = (plans.data?.length ?? 0) > 0;
  const allEvals = useMemo(() => evals.data ?? [], [evals.data]);
  const costRows: CostRow[] = useMemo(
    () =>
      ["oos", "actual"].flatMap((set) =>
        (["deterministic", "stochastic"] as const).flatMap((kind) => {
          const e = evalFor(allEvals, kind, set);
          return e
            ? [{ label: `${humanize(kind)} · ${set === "oos" ? "scenarios" : "actual"}`, roster: e.roster_cost, overtime: e.overtime_cost, temp: e.temp_cost, unmet: e.unmet_cost }]
            : [];
        }),
      ),
    [allEvals],
  );

  return (
    <PageContainer>
      <Callout icon={InfoIcon}>
        Wages, minutes per order, premiums and capacities are <b className="text-foreground">synthetic assumptions</b>{" "}
        (configs/optim.yaml), not Rohlik data. The plans show the method: a weekly roster of permanent workers (stage 1)
        with daily overtime, temps and unmet hours as recourse (stage 2).
      </Callout>

      {plans.error ? (
        <ErrorState error={plans.error} />
      ) : plans.loading ? (
        <div className="grid grid-cols-[repeat(auto-fit,minmax(190px,1fr))] gap-3">
          {Array.from({ length: 5 }, (_, i) => (
            <Kpi key={i} label="Loading" value="" loading />
          ))}
        </div>
      ) : !has ? (
        <EmptyState icon={UsersIcon} title="Staffing plans haven't been built yet">
          Once the final forecast exists, the optimiser solves a deterministic plan (from the point forecast) and a
          stochastic plan (from forecast scenarios), then evaluates both on out-of-sample scenarios and, where
          available, actual demand. The what-if below works as soon as the forecast lands.
        </EmptyState>
      ) : (
        <>
          <PlanKpis plans={plans.data ?? []} evals={allEvals} />
          <Card>
            <CardHeader
              icon={<WalletIcon />}
              title="Cost components"
              description="Roster, overtime, temps and the penalty for unmet hours, per plan, evaluated on forecast scenarios and on actual demand."
              actions={<AskButton prompt={promptText("s_backtests") ?? ""} />}
            />
            <CardBody>
              {evals.loading ? (
                <ChartSkeleton height={220} />
              ) : costRows.length === 0 ? (
                <EmptyState icon={WalletIcon} title="No evaluations yet" />
              ) : (
                <CostBars rows={costRows} height={Math.max(160, costRows.length * 46 + 40)} />
              )}
            </CardBody>
          </Card>
          <PlanDetail plans={plans.data ?? []} />
        </>
      )}

      <WhatIf />
    </PageContainer>
  );
}
