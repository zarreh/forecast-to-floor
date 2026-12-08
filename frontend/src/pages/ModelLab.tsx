import { ArrowDownIcon, ArrowUpDownIcon, ArrowUpIcon, BarChart3Icon, FlaskConicalIcon, ListOrderedIcon, TreesIcon } from "lucide-react";
import { useMemo, useState } from "react";

import { BarsChart } from "@/components/charts/BarsChart";
import { TimeChart } from "@/components/charts/TimeChart";
import { AskButton } from "@/components/chat/AskButton";
import { backtestPrompt, comparePrompt, featurePrompt } from "@/components/chat/askPrompts";
import { promptText } from "@/components/chat/followUps";
import { useAnalystView } from "@/components/chat/runtime";
import { pivot, setupLabels } from "@/components/chat/toolVisual";
import { PageContainer } from "@/components/page";
import { Badge, FamilyBadge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { MultiSelect, Segmented, Select, Switch } from "@/components/ui/controls";
import { ChartSkeleton, TableSkeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import type { Breakdown, LeaderboardRow, Split } from "@/lib/api";
import { addDays, date, humanize, int, pct, pctAxis, signedPct, splitSetup } from "@/lib/format";
import { FAMILIES, familyColor, familyLabel, familyOf, seriesColor } from "@/lib/palette";
import { useBacktest, useCompare, useFeatureImportance, useHolidays, useLeaderboard, useOrigins, useSetupFamilies, useWarehouses } from "@/lib/queries";
import { cn } from "@/lib/utils";

type SortKey = "wmape_mean" | "wmape_std" | "wmape_worst" | "bias_mean" | "mape_mean" | "duration_s" | "setup";

const COLUMNS: { key: SortKey; label: string; className?: string }[] = [
  { key: "setup", label: "Setup" },
  { key: "wmape_mean", label: "WMAPE" },
  { key: "wmape_std", label: "± std", className: "hidden @3xl/main:table-cell" },
  { key: "wmape_worst", label: "Worst", className: "hidden @3xl/main:table-cell" },
  { key: "bias_mean", label: "Bias" },
  { key: "mape_mean", label: "MAPE", className: "hidden @5xl/main:table-cell" },
  { key: "duration_s", label: "Runtime", className: "hidden @7xl/main:table-cell" },
];

const BREAKDOWNS: { value: Breakdown; label: string }[] = [
  { value: "warehouse", label: "Warehouse" },
  { value: "day_type", label: "Day type" },
  { value: "horizon_week", label: "Horizon week" },
  { value: "dow", label: "Day of week" },
  { value: "month", label: "Month" },
  { value: "origin", label: "Origin" },
];

const DOW = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

function breakdownLabel(b: Breakdown, key: string | number): string {
  const k = String(key);
  if (b === "dow" && /^\d$/.test(k)) return DOW[Number(k)] ?? k;
  if (b === "horizon_week") return `W${k}`;
  if (b === "day_type") return humanize(k);
  if (b === "origin") return date(k, "month");
  return k.replace("_", " ");
}

/** Bias as a soft chip: green when small, amber for over-forecast, red for under-forecast. */
function BiasCell({ v }: { v: number | null }) {
  if (v === null) return <span className="text-muted-foreground">–</span>;
  const tone = Math.abs(v) < 0.01 ? "success" : v > 0 ? "warning" : "danger";
  return <Badge tone={tone} className="tabular-nums">{signedPct(v, 2)}</Badge>;
}

function Leaderboard({ split, setSplit }: { split: Split; setSplit: (s: Split) => void }) {
  const [best, setBest] = useState(false);
  const [family, setFamily] = useState<string>("all");
  const [sort, setSort] = useState<{ key: SortKey; dir: 1 | -1 }>({ key: "wmape_mean", dir: 1 });
  const q = useLeaderboard(split, best);
  const rows = useMemo(() => {
    const data = (q.data ?? []).filter((r) => family === "all" || r.model_type === family);
    const val = (r: LeaderboardRow) => (sort.key === "setup" ? r.setup : (r[sort.key] ?? Number.POSITIVE_INFINITY));
    return [...data].sort((a, b) => {
      const x = val(a);
      const y = val(b);
      if (sort.key === "bias_mean") return (Math.abs(Number(x)) - Math.abs(Number(y))) * sort.dir;
      return (x < y ? -1 : x > y ? 1 : 0) * sort.dir;
    });
  }, [q.data, family, sort]);
  const families = useMemo(() => [...new Set((q.data ?? []).map((r) => r.model_type))], [q.data]);
  const bestWmape = Math.min(...(q.data ?? []).map((r) => r.wmape_mean));

  const header = (c: (typeof COLUMNS)[number]) => {
    const active = sort.key === c.key;
    const Icon = !active ? ArrowUpDownIcon : sort.dir === 1 ? ArrowUpIcon : ArrowDownIcon;
    return (
      <th key={c.key} className={cn("px-3 py-2 font-medium whitespace-nowrap", c.key === "setup" ? "sticky-col text-left" : "text-right", c.className)} aria-sort={active ? (sort.dir === 1 ? "ascending" : "descending") : "none"}>
        <button
          type="button"
          onClick={() => setSort((s) => ({ key: c.key, dir: s.key === c.key ? ((-s.dir) as 1 | -1) : 1 }))}
          className={cn("hover:text-foreground inline-flex cursor-pointer items-center gap-1", active && "text-foreground")}
        >
          {c.label}
          <Icon className="size-3 opacity-70" />
        </button>
      </th>
    );
  };

  return (
    <Card>
      <CardHeader
        icon={<ListOrderedIcon />}
        title="Backtest leaderboard"
        description={
          split === "tuning"
            ? "Seven tuning origins, used for every modelling decision. Bias: + over-forecast, − under-forecast (sorted by size)."
            : "Three held-back confirm origins, run for the finalists only."
        }
        actions={
          <>
            <Segmented<Split>
              label="Split"
              size="sm"
              value={split}
              onChange={setSplit}
              options={[
                { value: "tuning", label: "Tuning" },
                { value: "confirm", label: "Confirm" },
              ]}
            />
            <Switch checked={best} onChange={setBest} label="Best per family" />
            <AskButton prompt={promptText("m_winner") ?? ""} />
          </>
        }
      />
      <CardBody className="space-y-3">
        <div className="flex flex-wrap gap-1.5">
          {["all", ...FAMILIES.filter((f) => families.includes(f))].map((f) => (
            <button
              key={f}
              type="button"
              aria-pressed={family === f}
              onClick={() => setFamily(f)}
              className={cn(
                "inline-flex h-9 cursor-pointer items-center gap-1.5 rounded-full border px-2.5 text-xs font-medium md:h-7",
                family === f ? "border-primary/40 bg-primary-soft text-brand" : "text-muted-foreground hover:text-foreground",
              )}
            >
              {f !== "all" && <span className="size-2 rounded-full" style={{ background: familyColor(f) }} />}
              {f === "all" ? `All (${q.data?.length ?? 0})` : familyLabel(f)}
            </button>
          ))}
        </div>
        {q.error ? (
          <ErrorState error={q.error} />
        ) : q.loading ? (
          <TableSkeleton rows={8} />
        ) : rows.length === 0 ? (
          <EmptyState icon={ListOrderedIcon} title="No runs on this split" />
        ) : (
          <div className="max-h-[480px] overflow-auto rounded-lg border">
            <table className="w-full text-[13px]">
              <thead className="bg-subtle text-muted-foreground sticky top-0 z-10 text-[12px] [--sticky-bg:var(--subtle)]">
                <tr className="border-b">
                  <th className="hidden w-10 px-3 py-2 text-right font-medium @2xl/main:table-cell">#</th>
                  {COLUMNS.map(header)}
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => {
                  const { round, name } = splitSetup(r.setup);
                  return (
                    <tr key={r.setup} className="hover:bg-muted/50 hover:[--row-bg:color-mix(in_srgb,var(--subtle)_60%,transparent)] border-b last:border-0">
                      <td className="text-muted-foreground hidden px-3 py-2 text-right tabular-nums @2xl/main:table-cell">{i + 1}</td>
                      <td className="sticky-col max-w-[55vw] px-3 py-2">
                        <div className="flex min-w-0 items-center gap-2">
                          <FamilyBadge family={r.model_type} className="hidden @xl/main:inline-flex" />
                          <span title={familyLabel(r.model_type)} aria-label={familyLabel(r.model_type)} className="size-2 shrink-0 rounded-full @xl/main:hidden" style={{ background: familyColor(r.model_type) }} />
                          <span className="truncate font-mono text-[12px] font-medium">{name}</span>
                          <span className="text-muted-foreground hidden truncate text-[11px] @5xl/main:inline">{round}</span>
                        </div>
                      </td>
                      <td className="px-3 py-2 text-right font-semibold tabular-nums">
                        <span className={cn(r.wmape_mean === bestWmape && "text-success")}>{pct(r.wmape_mean)}</span>
                      </td>
                      <td className="text-muted-foreground hidden px-3 py-2 text-right tabular-nums @3xl/main:table-cell">{pct(r.wmape_std)}</td>
                      <td className="text-muted-foreground hidden px-3 py-2 text-right tabular-nums @3xl/main:table-cell">{pct(r.wmape_worst)}</td>
                      <td className="px-3 py-2 text-right">
                        <BiasCell v={r.bias_mean} />
                      </td>
                      <td className="text-muted-foreground hidden px-3 py-2 text-right tabular-nums @5xl/main:table-cell">{pct(r.mape_mean)}</td>
                      <td className="text-muted-foreground hidden px-3 py-2 text-right tabular-nums @7xl/main:table-cell">
                        {r.duration_s ? `${int(r.duration_s)} s` : "–"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </CardBody>
    </Card>
  );
}

function setupOptions(rows: readonly LeaderboardRow[]) {
  return rows.map((r) => ({
    value: r.setup,
    label: <span className="font-mono text-[12px]">{splitSetup(r.setup).name}</span>,
    hint: pct(r.wmape_mean),
    color: familyColor(r.model_type),
  }));
}

const summarize = (values: readonly string[]) =>
  values.length === 0 ? "None" : values.length === 1 ? splitSetup(values[0] ?? "").name : `${values.length} setups`;

function Compare({ split }: { split: Split }) {
  const all = useLeaderboard(split, false);
  const best = useLeaderboard(split, true);
  const families = useSetupFamilies();
  const [picked, setPicked] = useState<Record<Split, string[] | null>>({ tuning: null, confirm: null });
  const [breakdown, setBreakdown] = useState<Breakdown>("day_type");
  const setups = picked[split] ?? (best.data ?? []).map((r) => r.setup);
  const q = useCompare(setups, breakdown, split);
  const byLabel = BREAKDOWNS.find((b) => b.value === breakdown)?.label ?? breakdown;
  useAnalystView("Model Lab", { setups: picked[split] ? setups.join(", ") : "best of each family", by: byLabel.toLowerCase() }, "compare chart");
  const chart = useMemo(() => {
    const wide = pivot((q.data ?? []).map((r) => ({ ...r, key: String(r.key) })), "key", "setup", "wmape");
    return { rows: wide.rows.map((r) => ({ ...r, label: breakdownLabel(breakdown, String(r.key)) })), columns: wide.columns };
  }, [q.data, breakdown]);
  // Series in the order picked (leaderboard order by default), not the API's alphabetical order.
  const rank = (s: string) => (setups.includes(s) ? setups.indexOf(s) : setups.length);
  const columns = [...chart.columns].sort((a, b) => rank(a) - rank(b));
  const labels = setupLabels(columns);
  const colorFor = (s: string, i: number) => {
    const fams = columns.map((c) => familyOf(c, families));
    const f = familyOf(s, families);
    return new Set(fams).size === fams.length && f !== "other" ? familyColor(f) : seriesColor(i);
  };

  return (
    <Card>
      <CardHeader
        icon={<BarChart3Icon />}
        title="Compare setups"
        description={`WMAPE by ${byLabel.toLowerCase()} on ${split} origins. Defaults to the best of each family.`}
        actions={
          <>
            <MultiSelect
              label="Setups"
              values={setups}
              onChange={(v) => setPicked((p) => ({ ...p, [split]: v }))}
              options={setupOptions(all.data ?? [])}
              max={8}
              summary={summarize}
            />
            <Select label="By" value={breakdown} onChange={setBreakdown} options={BREAKDOWNS} />
            <AskButton prompt={comparePrompt(picked[split], byLabel, split)} />
          </>
        }
      />
      <CardBody>
        {q.error ? (
          <ErrorState error={q.error} />
        ) : setups.length === 0 ? (
          <EmptyState icon={BarChart3Icon} title="Pick at least one setup" />
        ) : q.loading || best.loading ? (
          <ChartSkeleton height={300} />
        ) : (
          <BarsChart
            data={chart.rows}
            category="label"
            height={300}
            series={columns.map((c, i) => ({ key: c, label: labels[c] ?? c, color: colorFor(c, i) }))}
            valueFormatter={(v) => pct(v)}
            axisFormatter={pctAxis}
            showLegend
          />
        )}
      </CardBody>
    </Card>
  );
}

function BacktestExplorer() {
  const origins = useOrigins();
  const wh = useWarehouses();
  const families = useSetupFamilies();
  const [origin, setOrigin] = useState<string | null>(null);
  const [warehouse, setWarehouse] = useState("Prague_1");
  const [picked, setPicked] = useState<Record<Split, string[] | null>>({ tuning: null, confirm: null });
  const o = origins.data?.find((x) => x.origin === origin) ?? origins.data?.find((x) => x.origin === "2023-05-15") ?? origins.data?.[0];
  const split: Split = o?.split ?? "tuning";
  const all = useLeaderboard(split, false);
  const best = useLeaderboard(split, true);
  const setups = picked[split] ?? (best.data ?? []).slice(0, 4).map((r) => r.setup);
  const q = useBacktest(setups, o?.origin, warehouse, split);
  useAnalystView("Model Lab", { origin: o?.origin, warehouse, setups: setups.slice(0, 4).join(", ") }, "backtest window");
  const holidays = useHolidays(warehouse, o && addDays(o.origin, 1), o && addDays(o.origin, 61));

  const chart = useMemo(() => {
    const rows = q.data ?? [];
    const wide = pivot(rows, "date", "setup", "yhat");
    const actual = new Map(rows.map((r) => [r.date, r.y]));
    return { rows: wide.rows.map((r) => ({ ...r, actual: actual.get(String(r.date)) ?? null })), columns: wide.columns };
  }, [q.data]);
  const labels = setupLabels(chart.columns);

  return (
    <Card>
      <CardHeader
        icon={<FlaskConicalIcon />}
        title="Backtest window explorer"
        description="One 61-day window after a forecast origin: actual orders against each setup's forecast."
        actions={
          <>
            <Select
              label="Origin"
              value={o?.origin ?? ""}
              onChange={setOrigin}
              options={(origins.data ?? []).map((x) => ({ value: x.origin, label: date(x.origin), group: x.split === "tuning" ? "Tuning origins" : "Confirm origins" }))}
            />
            <Select label="Warehouse" value={warehouse} onChange={setWarehouse} options={(wh.data ?? []).map((w) => ({ value: w.warehouse, label: w.warehouse }))} />
            <MultiSelect
              label="Setups"
              values={setups}
              onChange={(v) => setPicked((p) => ({ ...p, [split]: v }))}
              options={setupOptions(all.data ?? [])}
              max={6}
              summary={summarize}
            />
            {o && <AskButton prompt={backtestPrompt(setups, o.origin, warehouse)} />}
          </>
        }
      />
      <CardBody>
        {q.error ? (
          <ErrorState error={q.error} />
        ) : q.loading || origins.loading ? (
          <ChartSkeleton height={300} />
        ) : chart.rows.length === 0 ? (
          <EmptyState icon={FlaskConicalIcon} title="No predictions for this window">
            {warehouse} may have no history before this origin, or the selected setups weren't run on it.
          </EmptyState>
        ) : (
          <TimeChart
            height={300}
            data={chart.rows}
            holidays={holidays}
            series={[
              { key: "actual", label: "Actual", color: "var(--chart-actual)", width: 2 },
              ...chart.columns.map((c, i) => {
                const f = familyOf(c, families);
                return { key: c, label: labels[c] ?? c, color: f === "other" ? seriesColor(i) : familyColor(f), dashed: i > 0 && chart.columns.slice(0, i).some((p) => familyOf(p, families) === f) };
              }),
            ]}
          />
        )}
      </CardBody>
    </Card>
  );
}

function FeatureImportance() {
  const lb = useLeaderboard("tuning", false);
  const trees = useMemo(() => (lb.data ?? []).filter((r) => r.model_type === "lightgbm" || r.model_type === "xgboost"), [lb.data]);
  const [setup, setSetup] = useState<string | null>(null);
  const current = setup ?? trees[0]?.setup;
  const q = useFeatureImportance(current);
  const family = trees.find((t) => t.setup === current)?.model_type ?? "lightgbm";
  useAnalystView("Model Lab", { setup: current }, "feature importance");
  return (
    <Card>
      <CardHeader
        icon={<TreesIcon />}
        title="Feature importance"
        description="Gain share of the top 20 features for a tree model (LightGBM / XGBoost), from its tuning backtest run."
        actions={
          <>
            <Select
              label="Setup"
              value={current ?? ""}
              onChange={setSetup}
              options={trees.map((t) => ({ value: t.setup, label: `${splitSetup(t.setup).name} · ${pct(t.wmape_mean)}`, group: familyLabel(t.model_type) }))}
            />
            {current && <AskButton prompt={featurePrompt(current)} />}
          </>
        }
      />
      <CardBody>
        {q.error ? (
          <ErrorState error={q.error} />
        ) : q.loading || lb.loading ? (
          <ChartSkeleton height={420} />
        ) : !q.data?.length ? (
          <EmptyState icon={TreesIcon} title="No feature importance stored for this setup" />
        ) : (
          <BarsChart
            data={q.data}
            category="feature"
            layout="horizontal-bars"
            height={q.data.length * 22 + 40}
            series={[{ key: "importance", label: "Importance", color: familyColor(family) }]}
            valueFormatter={(v) => pct(v, 1)}
            axisFormatter={pctAxis}
            categoryWidth={150}
            categoryFormatter={(v) => String(v)}
          />
        )}
      </CardBody>
    </Card>
  );
}

export function ModelLabPage() {
  const [split, setSplit] = useState<Split>("tuning");
  useAnalystView("Model Lab", { split });
  return (
    <PageContainer>
      <Leaderboard split={split} setSplit={setSplit} />
      <Compare split={split} />
      <BacktestExplorer />
      <FeatureImportance />
    </PageContainer>
  );
}
