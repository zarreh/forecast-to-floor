import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

import { Skeleton } from "./skeleton";

export type DeltaTone = "good" | "bad" | "neutral";

/** A headline number with a label, optional sub-line and a delta pill. */
export function Kpi({
  label,
  value,
  sub,
  delta,
  deltaTone = "neutral",
  icon: Icon,
  loading,
  pending,
  className,
}: {
  label: ReactNode;
  value: ReactNode;
  sub?: ReactNode;
  delta?: ReactNode;
  deltaTone?: DeltaTone;
  icon?: LucideIcon;
  loading?: boolean;
  pending?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("bg-card shadow-card flex min-w-0 flex-col gap-1.5 rounded-xl border px-4 py-3.5", className)}>
      <div className="text-muted-foreground flex items-start gap-1.5 text-[11px] font-semibold tracking-[0.06em] uppercase">
        {Icon && <Icon className="size-3.5" />}
        <span className="leading-snug">{label}</span>
      </div>
      {loading ? (
        <Skeleton className="h-7 w-24" />
      ) : pending ? (
        <div className="flex items-center gap-2">
          <span className="text-muted-foreground text-xl font-semibold tracking-tight">Pending</span>
          <span className="relative flex size-2">
            <span className="bg-warning absolute inline-flex size-full animate-ping rounded-full opacity-60 motion-reduce:animate-none" />
            <span className="bg-warning relative inline-flex size-2 rounded-full" />
          </span>
        </div>
      ) : (
        <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1">
          <span className="text-2xl font-bold tracking-tight tabular-nums">{value}</span>
          {delta !== undefined && delta !== null && (
            <span
              className={cn(
                "rounded-md px-1.5 py-0.5 text-[11px] font-semibold tabular-nums",
                deltaTone === "good" && "bg-success-soft text-success",
                deltaTone === "bad" && "bg-danger-soft text-danger",
                deltaTone === "neutral" && "bg-muted text-muted-foreground",
              )}
            >
              {delta}
            </span>
          )}
        </div>
      )}
      {(sub || pending) && !loading && (
        <div className="text-muted-foreground truncate text-[12px]">{pending && pending !== true ? pending : sub}</div>
      )}
    </div>
  );
}
