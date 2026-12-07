import { useAuiState } from "@assistant-ui/react";
import {
  BarChart3Icon,
  CalendarRangeIcon,
  CheckIcon,
  ChevronDownIcon,
  DatabaseIcon,
  DatabaseZapIcon,
  FlaskConicalIcon,
  Loader2Icon,
  type LucideIcon,
  SlidersHorizontalIcon,
  TableIcon,
  TrendingUpIcon,
  TrophyIcon,
  UsersIcon,
  WarehouseIcon,
  WrenchIcon,
} from "lucide-react";
import { type ReactNode, useEffect, useState } from "react";

import { cn } from "@/lib/utils";

import { toolLabel } from "./toolVisual";

const ICONS: Record<string, LucideIcon> = {
  list_warehouses: WarehouseIcon,
  get_actual_orders: CalendarRangeIcon,
  get_forecast: TrendingUpIcon,
  get_model_leaderboard: TrophyIcon,
  compare_models: BarChart3Icon,
  get_backtest_series: FlaskConicalIcon,
  get_feature_importance: BarChart3Icon,
  get_staffing_plan: UsersIcon,
  get_roster: TableIcon,
  run_staffing_what_if: SlidersHorizontalIcon,
  describe_tables: DatabaseIcon,
  run_sql: DatabaseZapIcon,
};

/** One tool call on the timeline: its icon, or a spinner while it runs. */
export function Step({ toolName, status, isError }: { toolName: string; status: { type: string }; isError?: boolean }) {
  const Icon = ICONS[toolName] ?? WrenchIcon;
  const running = status.type === "running";
  return (
    <li className="relative flex items-center gap-2.5">
      <span className="bg-card relative z-10 grid size-6 shrink-0 place-items-center rounded-full border">
        {running ? (
          <Loader2Icon className="text-primary size-3.5 animate-spin motion-reduce:animate-none" />
        ) : (
          <Icon className={cn("size-3.5", isError ? "text-danger" : "text-muted-foreground")} />
        )}
      </span>
      <span className={cn("min-w-0 truncate", running ? "text-foreground" : "text-muted-foreground")}>{toolLabel(toolName)}</span>
    </li>
  );
}

function useElapsed(running: boolean): number | null {
  const [start] = useState(() => (running ? performance.now() : null));
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    if (start === null || !running) return;
    const t = setInterval(() => setSeconds(Math.round((performance.now() - start) / 1000)), 1000);
    return () => clearInterval(t);
  }, [start, running]);
  return start === null ? null : seconds;
}

/** The turn's tool calls as a compact timeline: open while running, folded to a count when done. */
export function Steps({ count, children }: { count: number; children: ReactNode }) {
  const running = useAuiState((s) => s.message.status?.type === "running");
  const elapsed = useElapsed(running);
  const [open, setOpen] = useState<boolean | null>(null);
  const isOpen = open ?? running;
  return (
    <div className="bg-subtle rounded-lg border px-3 py-2 text-[13px]">
      <button
        type="button"
        aria-expanded={isOpen}
        onClick={() => setOpen(!isOpen)}
        className="text-muted-foreground flex w-full cursor-pointer items-center gap-2 select-none"
      >
        {running ? (
          <Loader2Icon className="text-primary size-3.5 animate-spin motion-reduce:animate-none" />
        ) : (
          <CheckIcon className="text-success size-3.5" />
        )}
        <span className={cn(running && "text-foreground font-medium")}>
          {running ? "Working on it" : `Used ${count} ${count === 1 ? "tool" : "tools"}`}
        </span>
        {elapsed !== null && elapsed > 0 && <span className="tabular-nums">· {elapsed}s</span>}
        <ChevronDownIcon className={cn("ms-auto size-4 transition-transform", isOpen && "rotate-180")} />
      </button>
      {isOpen && (
        <ol className="relative mt-2.5 mb-0.5 space-y-2 before:absolute before:inset-y-3 before:start-3 before:border-s before:content-['']">
          {children}
        </ol>
      )}
    </div>
  );
}
