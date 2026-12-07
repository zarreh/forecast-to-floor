import { AlertTriangleIcon, type LucideIcon, RefreshCwIcon } from "lucide-react";
import type { ReactNode } from "react";

import { errorMessage } from "@/lib/api";
import { cn } from "@/lib/utils";

export function EmptyState({
  icon: Icon,
  title,
  children,
  action,
  className,
}: {
  icon: LucideIcon;
  title: ReactNode;
  children?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "bg-subtle flex flex-col items-center justify-center gap-3 rounded-xl border border-dashed px-6 py-10 text-center",
        className,
      )}
    >
      <span className="bg-card text-muted-foreground grid size-10 place-items-center rounded-xl border shadow-card">
        <Icon className="size-5" />
      </span>
      <div className="max-w-md space-y-1">
        <p className="text-sm font-semibold">{title}</p>
        {children && <div className="text-muted-foreground text-[13px] leading-5">{children}</div>}
      </div>
      {action}
    </div>
  );
}

export function ErrorState({ error, onRetry, className }: { error: unknown; onRetry?: () => void; className?: string }) {
  return (
    <div
      role="alert"
      className={cn("border-danger/30 bg-danger-soft text-danger flex items-start gap-2.5 rounded-lg border px-3.5 py-3 text-[13px]", className)}
    >
      <AlertTriangleIcon className="mt-0.5 size-4 shrink-0" />
      <p className="min-w-0 flex-1">{errorMessage(error)}</p>
      {onRetry && (
        <button type="button" onClick={onRetry} className="inline-flex items-center gap-1 font-medium underline-offset-2 hover:underline">
          <RefreshCwIcon className="size-3.5" /> Retry
        </button>
      )}
    </div>
  );
}

export function Callout({
  icon: Icon,
  children,
  tone = "neutral",
  className,
}: {
  icon: LucideIcon;
  children: ReactNode;
  tone?: "neutral" | "warning" | "primary";
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex items-start gap-2.5 rounded-lg border px-3.5 py-2.5 text-[13px] leading-5",
        tone === "neutral" && "bg-subtle text-muted-foreground",
        tone === "warning" && "border-warning/30 bg-warning-soft text-foreground",
        tone === "primary" && "border-primary/25 bg-primary-soft text-foreground",
        className,
      )}
    >
      <Icon className={cn("mt-0.5 size-4 shrink-0", tone === "warning" ? "text-warning" : tone === "primary" ? "text-primary" : "")} />
      <div className="min-w-0">{children}</div>
    </div>
  );
}
