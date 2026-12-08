import {
  ArrowRightIcon,
  ArrowUpIcon,
  BrainCircuitIcon,
  CalculatorIcon,
  CheckCircle2Icon,
  DatabaseIcon,
  GaugeIcon,
  MessageSquareTextIcon,
  SparklesIcon,
  TelescopeIcon,
  TerminalSquareIcon,
  TrendingUpIcon,
  TrophyIcon,
  UsersIcon,
  WalletIcon,
} from "lucide-react";
import { type FormEvent, useState } from "react";

import { BarsChart } from "@/components/charts/BarsChart";
import { AskButton } from "@/components/chat/AskButton";
import { promptText } from "@/components/chat/followUps";
import { type Prompt, promptById } from "@/components/chat/prompts";
import { useAnalystView, useChat } from "@/components/chat/runtime";
import { SHORTCUT } from "@/components/layout/Header";
import { PageContainer } from "@/components/page";
import { Button } from "@/components/ui/button";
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
    to: "/analyst",
    cta: "Ask the analyst",
  },
];

const METHOD = [
  "Rolling-origin backtests: each origin trains on history before it and forecasts the next 61 days, like the test period.",
  "Seven tuning origins drive every modelling decision; three later confirm origins are held back to check the choice.",
  "The Kaggle test period (Mar 16 – May 15, 2024) is never used for tuning or model selection, only for the final forecast.",
  "No leakage: train-only columns enter only as values known at the forecast origin, never as future covariates.",
  "Metrics: WMAPE (lower is better) and bias (+ over-forecast, − under-forecast); MAPE for Kaggle parity.",
];

/** Starter questions in the hero: two the dashboard answers, two it doesn't. */
const HERO_PROMPTS = ["s_whatif", "d_busiest", "f_munich", "s_assumptions"].map(promptById).filter((p): p is Prompt => !!p);

const REACH = [
  { Icon: DatabaseIcon, text: "Orders, holidays, weather and shutdowns" },
  { Icon: BrainCircuitIcon, text: "Every backtest, breakdown and feature" },
  { Icon: UsersIcon, text: "Staffing plans and live MILP what-ifs" },
  { Icon: TerminalSquareIcon, text: "Guarded read-only SQL for the rest" },
];

/** The analyst, up front: a question box, starter prompts and what it can reach. */
function AnalystHero() {
  const { ask } = useChat();
  const [question, setQuestion] = useState("");
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const q = question.trim();
    if (!q) return;
    ask(q);
    setQuestion("");
  };
  return (
    <section aria-labelledby="hero-title" className="border-primary/25 from-primary-soft to-card shadow-card rounded-2xl border bg-linear-to-br from-30% p-4 md:p-6">
      <div className="grid gap-6 @4xl/main:grid-cols-[minmax(0,1fr)_260px]">
        <div className="min-w-0 space-y-3.5">
          <div className="flex items-center gap-3">
            <span className="bg-primary text-primary-foreground grid size-10 shrink-0 place-items-center rounded-xl shadow-card">
              <SparklesIcon className="size-5" />
            </span>
            <div>
              <p className="text-brand text-[11px] font-bold tracking-[0.12em] uppercase">AI analyst</p>
              <h2 id="hero-title" className="text-[19px] leading-tight font-semibold tracking-tight">
                Ask the Floor Analyst
              </h2>
            </div>
          </div>
          <p className="text-muted-foreground max-w-2xl text-[13.5px] leading-relaxed">
            Ask about the orders, the models or the staffing plans in plain language. An AI agent answers with tool calls
            on this project&apos;s database, draws the result as a chart or table, and can re-solve the staffing plan live,
            including for questions this dashboard doesn&apos;t show.
          </p>
          <form onSubmit={submit} className="bg-card focus-within:border-primary/50 focus-within:ring-primary/15 flex items-center gap-2 rounded-xl border p-1.5 shadow-card transition-shadow focus-within:ring-4">
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              maxLength={1000}
              aria-label="Ask the Floor Analyst"
              placeholder="e.g. What were the 10 busiest days on record?"
              className="placeholder:text-muted-foreground min-w-0 flex-1 bg-transparent px-2.5 py-2 text-base outline-none md:text-[14px]"
            />
            <Button type="submit" disabled={!question.trim()} aria-label="Ask">
              <ArrowUpIcon /> <span className="hidden sm:inline">Ask</span>
            </Button>
          </form>
          <div className="flex flex-wrap gap-2">
            {HERO_PROMPTS.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => ask(p.text)}
                title={p.beyond ? "Not on the dashboard: the analyst works it out from the database" : undefined}
                className="bg-card hover:border-primary/50 hover:text-brand inline-flex cursor-pointer items-center gap-1.5 rounded-full border px-3 py-1.5 text-left text-[12.5px] transition-colors"
              >
                {p.beyond && <TelescopeIcon className="text-info size-3.5 shrink-0" />}
                {p.text}
              </button>
            ))}
          </div>
        </div>
        <div className="hidden flex-col justify-center gap-3 border-s ps-6 @4xl/main:flex">
          <p className="text-[12px] font-semibold">What it can reach</p>
          <ul className="space-y-2.5">
            {REACH.map(({ Icon, text }) => (
              <li key={text} className="text-muted-foreground flex items-start gap-2 text-[12.5px] leading-snug">
                <Icon className="text-brand mt-0.5 size-3.5 shrink-0" />
                {text}
              </li>
            ))}
          </ul>
          <Link to="/analyst" className="text-brand inline-flex items-center gap-1 text-[12.5px] font-medium hover:underline">
            All prompts on the Ask AI page <ArrowRightIcon className="size-3.5" />
          </Link>
          <p className="text-muted-foreground text-[11.5px]">
            Shortcut: <kbd className="bg-card rounded border px-1.5 py-px font-sans text-[11px] font-semibold">{SHORTCUT}</kbd>
          </p>
        </div>
      </div>
    </section>
  );
}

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
    <div className="grid grid-cols-2 gap-3 @3xl/main:grid-cols-3 @7xl/main:grid-cols-6">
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
          <>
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
            <AskButton prompt={promptText("m_winner") ?? ""} />
          </>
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
              series={[{ key: "wmape", label: "WMAPE", color: "var(--chart-muted)", errorKey: "std" }]}
              barColor={(r) => familyColor(String(r.model_type))}
              valueFormatter={(v) => pct(v)}
              axisFormatter={pctAxis}
              categoryWidth={84}
            />
            <div className="text-muted-foreground mt-3 grid grid-cols-1 gap-x-6 gap-y-1 text-[12px] @xl/main:grid-cols-2">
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
  useAnalystView("Overview");
  const plan = data?.plans.find((p) => p.kind === "stochastic") ?? data?.plans[0];
  const costNote = plan ? eur(plan.expected_cost, { compact: true }) : null;

  return (
    <PageContainer
      title="From an orders forecast to people on the floor"
      intro={
        <>
          Rohlik's e-grocery warehouses in Prague, Brno, Budapest, Munich and Frankfurt: forecast daily orders, decide how
          many people to roster on which shifts, and ask an AI analyst why.
          {costNote && <> Expected staffing cost for the test period: {costNote}.</>}
        </>
      }
    >
      <AnalystHero />

      <section aria-label="Forecast, optimize, explain" className="grid gap-3 @2xl/main:grid-cols-3">
        {STEPS.map((s) => (
          <Link
            key={s.n}
            to={s.to}
            className="group bg-card shadow-card hover:border-primary/50 flex flex-col gap-2 rounded-xl border p-4 transition-colors"
          >
            <div className="flex items-center gap-2.5">
              <span className="bg-primary/10 text-brand grid size-8 place-items-center rounded-lg">
                <s.icon className="size-4" />
              </span>
              <span className="text-muted-foreground text-[11px] font-semibold tracking-[0.08em] uppercase">Step {s.n}</span>
            </div>
            <h3 className="text-[15px] font-semibold">{s.title}</h3>
            <p className="text-muted-foreground text-[13px] leading-relaxed">{s.body}</p>
            <span className="text-brand mt-auto inline-flex items-center gap-1 pt-1 text-[12.5px] font-medium">
              {s.cta} <ArrowRightIcon className="size-3.5 transition-transform group-hover:translate-x-0.5" />
            </span>
          </Link>
        ))}
      </section>

      {error ? <ErrorState error={error} /> : <Kpis data={data} loading={loading} />}

      <div className="grid gap-6 @5xl/main:grid-cols-5">
        <div className="@5xl/main:col-span-3">
          <FamilyChart data={data} loading={loading} />
        </div>
        <div className="flex flex-col gap-6 @5xl/main:col-span-2">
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
        </div>
      </div>
    </PageContainer>
  );
}
