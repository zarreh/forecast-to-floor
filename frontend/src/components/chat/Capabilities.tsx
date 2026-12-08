import { BookOpenIcon, DatabaseIcon, type LucideIcon, TerminalSquareIcon, TrendingUpIcon, UsersIcon } from "lucide-react";

import { toolLabel } from "./toolVisual";

const GROUPS: { Icon: LucideIcon; title: string; body: string; tools: string[] }[] = [
  {
    Icon: DatabaseIcon,
    title: "Orders and calendar",
    body: "Daily orders for seven warehouses, with holidays, weather and shutdown flags.",
    tools: ["list_warehouses", "get_actual_orders"],
  },
  {
    Icon: TrendingUpIcon,
    title: "Forecast and backtests",
    body: "The final forecast and its 80% band, why each day is what it is (SHAP), every experiment's backtest, breakdowns, single windows and feature importance.",
    tools: ["get_forecast", "explain_forecast", "get_model_leaderboard", "compare_models", "get_backtest_series", "get_feature_importance"],
  },
  {
    Icon: UsersIcon,
    title: "Staffing",
    body: "Both staffing plans and their rosters, plus a what-if that re-solves the MILP in seconds.",
    tools: ["get_staffing_plan", "get_roster", "run_staffing_what_if"],
  },
  {
    Icon: TerminalSquareIcon,
    title: "Read-only SQL",
    body: "Anything else: one guarded SELECT over the core, forecast and optim schemas, drawn as the chart that fits (bars, lines, heatmap, small multiples, scatter).",
    tools: ["describe_tables", "run_sql"],
  },
];

const HOW = [
  "A LangGraph agent, streamed to this page over AG-UI.",
  "Every number comes from a tool call and is drawn as a chart, with its rows and SQL a click away.",
  "It sees the page and selection you're on, so “this” works.",
  "Off-topic questions get a polite refusal.",
];

export const DOCS_AGENT_URL = "https://docs-f2f.zarreh.ai/agent/";

/** What the Floor Analyst can reach: its 13 tools in four groups, and how it works. */
export function Capabilities() {
  return (
    <div className="space-y-4">
      <ul className="space-y-3">
        {GROUPS.map(({ Icon, title, body, tools }) => (
          <li key={title} className="flex gap-3">
            <span className="bg-primary-soft text-brand grid size-8 shrink-0 place-items-center rounded-lg">
              <Icon className="size-4" />
            </span>
            <div className="min-w-0">
              <p className="text-[13px] font-semibold">{title}</p>
              <p className="text-muted-foreground text-[12.5px] leading-relaxed">{body}</p>
              <p className="mt-1 flex flex-wrap gap-1">
                {tools.map((t) => (
                  <code key={t} title={toolLabel(t)} className="bg-subtle rounded px-1.5 py-px font-mono text-[10.5px]">
                    {t}
                  </code>
                ))}
              </p>
            </div>
          </li>
        ))}
      </ul>
      <ul className="text-muted-foreground space-y-1 border-t pt-3 text-[12.5px] leading-relaxed">
        {HOW.map((h) => (
          <li key={h} className="flex gap-2">
            <span aria-hidden className="bg-primary mt-2 size-1 shrink-0 rounded-full" />
            {h}
          </li>
        ))}
      </ul>
      <a href={DOCS_AGENT_URL} target="_blank" rel="noreferrer" className="text-brand inline-flex items-center gap-1.5 text-[12.5px] font-medium hover:underline">
        <BookOpenIcon className="size-3.5" /> How the agent is built
      </a>
    </div>
  );
}
