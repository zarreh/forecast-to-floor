import type { HTMLAttributes } from "react";

import { cn } from "@/lib/utils";
import { familyColor, familyLabel } from "@/lib/palette";

type Tone = "neutral" | "primary" | "success" | "warning" | "danger";
const TONES: Record<Tone, string> = {
  neutral: "bg-muted text-muted-foreground",
  primary: "bg-primary-soft text-primary",
  success: "bg-success-soft text-success",
  warning: "bg-warning-soft text-warning",
  danger: "bg-danger-soft text-danger",
};

export function Badge({ className, tone = "neutral", ...props }: HTMLAttributes<HTMLSpanElement> & { tone?: Tone }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] leading-4 font-medium whitespace-nowrap",
        TONES[tone],
        className,
      )}
      {...props}
    />
  );
}

/** A model family pill with its chart colour as a dot. */
export function FamilyBadge({ family, className }: { family: string; className?: string }) {
  return (
    <span
      className={cn(
        "bg-card inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[11px] leading-4 font-medium whitespace-nowrap",
        className,
      )}
    >
      <span className="size-1.5 rounded-full" style={{ background: familyColor(family) }} />
      {familyLabel(family)}
    </span>
  );
}
