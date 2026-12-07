import type { CSSProperties } from "react";

import { cn } from "@/lib/utils";

export function Skeleton({ className, style }: { className?: string; style?: CSSProperties }) {
  return <div aria-hidden style={style} className={cn("bg-muted animate-pulse rounded-md motion-reduce:animate-none", className)} />;
}

const BARS = [40, 65, 52, 80, 58, 72, 45, 88, 62, 70, 50, 76, 60, 84];

export function ChartSkeleton({ height = 280 }: { height?: number }) {
  return (
    <div role="status" aria-label="Loading chart" className="flex items-end gap-1.5 px-1" style={{ height }}>
      {BARS.map((h, i) => (
        <Skeleton key={i} className="flex-1 rounded-sm opacity-70" style={{ height: `${h}%` }} />
      ))}
    </div>
  );
}

export function TableSkeleton({ rows = 6 }: { rows?: number }) {
  return (
    <div role="status" aria-label="Loading table" className="space-y-2">
      <Skeleton className="h-8 w-full" />
      {Array.from({ length: rows }, (_, i) => (
        <Skeleton key={i} className="h-7 w-full opacity-70" />
      ))}
    </div>
  );
}
