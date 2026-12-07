import {
  ArrowRightIcon,
  BrainCircuitIcon,
  CalculatorIcon,
  CheckCircle2Icon,
  GaugeIcon,
  MessageSquareTextIcon,
  SparklesIcon,
  TrendingUpIcon,
  TrophyIcon,
  UsersIcon,
  WalletIcon,
} from "lucide-react";
import { useState } from "react";

import { BarsChart } from "@/components/charts/BarsChart";
import { useChat } from "@/components/chat/runtime";
import { SUGGESTED_QUESTIONS } from "@/components/chat/Thread";
import { PageContainer } from "@/components/page";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Segmented } from "@/components/ui/controls";
import { Kpi } from "@/components/ui/kpi";
import { ChartSkeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import type { Overview, PlanEvaluation, Split } from "@/lib/api";
import { eur, int, pct, pctAxis, signedEur, signedInt, signedPct, splitSetup } from "@/lib/format";
import { familyColor, familyLabel } from "@/lib/palette";
import { useOverview } from "@/lib/queries";
import { Link, type Route } from "@/lib/router";

const STEPS: { n: number; title: string; body: string; icon: typeof TrendingUpIcon; to: Route; cta: string }[] = [
  {
    n: 1,
    title: "Forecast",
    body: "Daily orders for 7 warehouses, 61 days ahead, chosen by rolling-origin backtests across six model families.",
    icon: TrendingUpIcon,
    to: "/forecast",
    cta: "See the forecast",
  },
  {
    n: 2,
    title: "Optimize",
    body: "A two-stage MILP turns forecast scenarios into a weekly roster plus daily overtime, temps and unmet hours.",
    icon: CalculatorIcon,
    to: "/staffing",
    cta: "Open staffing",
  },
  {
    n: 3,
    title: "Explain",
    body: "The Floor Analyst, a LangGraph agent, answers questions with tool calls on the same database.",
    icon: MessageSquareTextIcon,
    to: "/models",
    cta: "Explore the models",
  },
];

const METHOD = [
  "Rolling-origin backtests: each origin trains on history before it and forecasts the next 61 days, like the test period.",
  "Seven tuning origins drive every modelling decision; three later confirm origins are held back to check the choice.",
  "The Kaggle test period (Mar 16 – May 15, 2024) is never used for tuning or model selection, only for the final forecast.",
  "No leakage: train-only columns enter only as values known at the forecast origin, never as future covariates.",
  "Metrics: WMAPE (lower is better) and bias (+ over-forecast, − under-forecast); MAPE for Kaggle parity.",
];

function planTotals(evals: readonly PlanEvaluation[], demandSet: string) {
  const pick = (kind: string) => evals.find((e) => e.kind === kind && e.demand_set === demandSet && e.warehouse === "ALL");
  return { det: pick("deterministic"), sto: pick("stochastic") };
}

function Kpis({ data, loading }: { data: Overview | undefined; loading: boolean }) {
  const run = data?.final_run ?? null;
  const bestTuning = data?.best_by_family[0];
  const bestConfirm = data?.confirm_by_family[0];
  const det = data?.plans.find((p) => p.kind === "deterministic");
  const sto = data?.plans.find((p) => p.kind === "stochastic");
  const oos = planTotals(data?.plan_evaluations ?? [], "oos");
  const detCost = oos.det?.total_cost ?? det?.expected_cost;
  const stoCost = oos.sto?.total_cost ?? sto?.expected_cost;
  const costDelta = detCost !== undefined && stoCost !== undefined ? stoCost - detCost : undefined;
  const modelName = run ? splitSetup(run.setup).name : undefined;
  const confirmWmape = run?.confirm_wmape ?? bestConfirm?.wmape_mean;

  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-3 2xl:grid-cols-6">
      <Kpi
        icon={TrophyIcon}
        label="Final model"
        loading={loading}
        value={<span className="text-xl">{modelName}</span>}
        pending={!run ? (bestTuning ? `Leading: ${splitSetup(bestTuning.setup).name}` : true) : undefined}
        sub={run ? splitSetup(run.setup).round || "selected on tuning origins" : undefined}
      />
      <Kpi
        icon={GaugeIcon}
        label="WMAPE · confirm origins"
        loading={loading}
        value={pct(confirmWmape)}
        pending={confirmWmape === undefined || confirmWmape === null ? true : undefined}
        sub={run ? `Tuning ${pct(run.tuning_wmape)}` : bestConfirm ? `Best confirmed: ${splitSetup(bestConfirm.setup).name}` : undefined}
      />
      <Kpi
        icon={CheckCircle2Icon}
        label="Kaggle MAPE · private"
        loading={loading}
        value={pct(run?.kaggle_private_mape)}
        pending={run?.kaggle_private_mape == null ? "Late submission pending" : undefined}
        sub={run?.kaggle_public_mape != null ? `Public ${pct(run.kaggle_public_mape)}` : undefined}
      />
      <Kpi
        icon={WalletIcon}
        label="Stochastic vs deterministic"
        loading={loading}
        value={signedEur(costDelta, { compact: true })}
        delta={costDelta !== undefined && detCost ? signedPct(costDelta / detCost) : undefined}
        deltaTone={costDelta === undefined ? "neutral" : costDelta < 0 ? "good" : "bad"}
        pending={costDelta === undefined ? "Staffing study pending" : undefined}
        sub={costDelta !== undefined ? "Expected out-of-sample cost" : undefined}
      />
      <Kpi
        icon={UsersIcon}
        label="Headcount · stochastic plan"
        loading={loading}
        value={int(sto?.headcount)}
        delta={sto && det ? signedInt(sto.headcount - det.headcount) : undefined}
        pending={!sto ? "Staffing study pending" : undefined}
        sub={det ? `Deterministic ${int(det.headcount)}` : undefined}
      />
      <Kpi
        icon={BrainCircuitIcon}
        label="Backtested model families"
        loading={loading}
        value={int(data?.best_by_family.length)}
        sub={`${int(data?.warehouses.length)} warehouses · 3 countries`}
      />
    </div>
  );
}

function FamilyChart({ data, loading }: { data: Overview | undefined; loading: boolean }) {
  const [split, setSplit] = useState<Split>("tuning");
  const rows = (split === "tuning" ? data?.best_by_family : data?.confirm_by_family) ?? [];
  return (
    <Card>
      <CardHeader
        title="Best of each model family"
        description="Mean WMAPE over backtest origins (whiskers ± 1 std across origins). Lower is better."
        actions={
          <Segmented<Split>
            label="Backtest split"
            size="sm"
            value={split}
            onChange={setSplit}
            options={[
              { value: "tuning", label: "Tuning (7)" },
              { value: "confirm", label: "Confirm (3)" },
            ]}
          />
        }
      />
      <CardBody>
        {loading ? (
          <ChartSkeleton height={240} />
        ) : rows.length === 0 ? (
          <EmptyState icon={BrainCircuitIcon} title="No backtests on this split yet">
            Confirm origins are run only for the finalists.
          </EmptyState>
        ) : (
          <>
            <BarsChart
              data={rows.map((r) => ({
                family: familyLabel(r.model_type),
                model_type: r.model_type,
                wmape: r.wmape_mean,
                std: r.wmape_std ?? 0,
                setup: r.setup,
              }))}
              category="family"
              layout="horizontal-bars"
              height={Math.max(120, rows.length * 40 + 30)}
              series={[{ key: "wmape", label: "WMAPE", color: "var(--chart-1)", errorKey: "std" }]}
              barColor={(r) => familyColor(String(r.model_type))}
              valueFormatter={(v) => pct(v)}
              axisFormatter={pctAxis}
              categoryWidth={84}
            />
            <div className="text-muted-foreground mt-3 grid grid-cols-1 gap-x-6 gap-y-1 text-[12px] sm:grid-cols-2">
              {rows.map((r) => (
                <div key={r.setup} className="flex items-center gap-2 truncate">
                  <span className="size-2 shrink-0 rounded-full" style={{ background: familyColor(r.model_type) }} />
                  <span className="text-foreground font-medium">{familyLabel(r.model_type)}</span>
                  <span className="truncate font-mono text-[11px]">{splitSetup(r.setup).name}</span>
                  <span className="ms-auto tabular-nums">
                    {pct(r.wmape_mean)} ± {pct(r.wmape_std)}
                  </span>
                </div>
              ))}
            </div>
          </>
        )}
      </CardBody>
    </Card>
  );
}

export function OverviewPage() {
  const { data, error, loading } = useOverview();
  const { ask } = useChat();
  const plan = data?.plans.find((p) => p.kind === "stochastic") ?? data?.plans[0];
  const costNote = plan ? eur(plan.expected_cost, { compact: true }) : null;

  return (
    <PageContainer>
      <section className="bg-card shadow-card relative overflow-hidden rounded-2xl border">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 opacity-60 [background:radial-gradient(600px_200px_at_0%_0%,var(--primary-soft),transparent_70%)]"
        />
        <div className="relative space-y-5 p-5 md:p-7">
          <div className="max-w-3xl space-y-2">
            <span className="bg-primary-soft text-primary inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11.5px] font-semibold">
              <SparklesIcon className="size-3.5" /> Forecast → Optimize → Explain
            </span>
            <h2 className="text-2xl font-semibold tracking-tight md:text-[28px]">From an orders forecast to people on the floor</h2>
            <p className="text-muted-foreground text-[14px] leading-relaxed">
              Rohlik's e-grocery warehouses in Prague, Brno, Budapest, Munich and Frankfurt: forecast daily orders,
              decide how many people to roster on which shifts, and ask an AI analyst why.
              {costNote && <> Expected staffing cost for the test period: {costNote}.</>}
            </p>
          </div>
          <div className="grid gap-3 md:grid-cols-3">
            {STEPS.map((s) => (
              <Link
                key={s.n}
                to={s.to}
                className="group bg-background/60 hover:border-primary/40 flex flex-col gap-2 rounded-xl border p-4 transition-colors"
              >
                <div className="flex items-center gap-2.5">
                  <span className="bg-primary text-primary-foreground grid size-8 place-items-center rounded-lg">
                    <s.icon className="size-4" />
                  </span>
                  <span className="text-muted-foreground text-[11px] font-semibold tracking-wider uppercase">Step {s.n}</span>
                </div>
                <h3 className="text-[15px] font-semibold">{s.title}</h3>
                <p className="text-muted-foreground text-[13px] leading-relaxed">{s.body}</p>
                <span className="text-primary mt-auto inline-flex items-center gap-1 pt-1 text-[12.5px] font-medium">
                  {s.cta} <ArrowRightIcon className="size-3.5 transition-transform group-hover:translate-x-0.5" />
                </span>
              </Link>
            ))}
          </div>
        </div>
      </section>

      {error ? <ErrorState error={error} /> : <Kpis data={data} loading={loading} />}

      <div className="grid gap-6 xl:grid-cols-5">
        <div className="xl:col-span-3">
          <FamilyChart data={data} loading={loading} />
        </div>
        <div className="flex flex-col gap-6 xl:col-span-2">
          <Card>
            <CardHeader title="Methodology" description="How the model was chosen without peeking at the test period." />
            <CardBody>
              <ul className="space-y-2.5 text-[13px] leading-relaxed">
                {METHOD.map((m) => (
                  <li key={m} className="flex gap-2.5">
                    <CheckCircle2Icon className="text-success mt-0.5 size-4 shrink-0" />
                    <span>{m}</span>
                  </li>
                ))}
              </ul>
            </CardBody>
          </Card>
          <Card>
            <CardHeader
              icon={<SparklesIcon />}
              title="Ask the Floor Analyst"
              description="Opens the chat panel and sends the question."
            />
            <CardBody className="flex flex-wrap gap-2">
              {SUGGESTED_QUESTIONS.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => ask(q)}
                  className="bg-subtle hover:border-primary/40 hover:text-primary cursor-pointer rounded-full border px-3 py-1.5 text-left text-[12.5px] transition-colors"
                >
                  {q}
                </button>
              ))}
            </CardBody>
          </Card>
        </div>
      </div>
    </PageContainer>
  );
}
