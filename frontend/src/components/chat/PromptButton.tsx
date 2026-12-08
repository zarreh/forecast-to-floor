import { ArrowRightIcon, TelescopeIcon } from "lucide-react";

import { cn } from "@/lib/utils";

import { CATEGORIES, type Prompt } from "./prompts";

/** Marks a prompt whose answer no dashboard page shows. */
export function BeyondBadge({ className }: { className?: string }) {
  return (
    <span className={cn("bg-info-soft text-info inline-flex shrink-0 items-center gap-1 rounded-full px-1.5 py-px text-[10.5px] font-semibold whitespace-nowrap", className)}>
      <TelescopeIcon className="size-3" />
      Not on the dashboard
    </span>
  );
}

/** One ready-to-run question: its category icon, the text, and (optionally) how the agent answers it. */
export function PromptButton({ prompt, onClick, showHow = false }: { prompt: Prompt; onClick: () => void; showHow?: boolean }) {
  const { Icon, label } = CATEGORIES[prompt.category];
  return (
    <button
      type="button"
      onClick={onClick}
      className="group bg-card hover:border-primary/50 hover:bg-primary-soft focus-visible:border-primary/50 flex w-full cursor-pointer items-start gap-2.5 rounded-lg border px-3 py-2 text-start transition-colors"
    >
      <Icon aria-label={label} className="text-muted-foreground group-hover:text-brand mt-0.5 size-4 shrink-0 transition-colors" />
      <span className="min-w-0 flex-1">
        <span className="block text-[13px] leading-snug">{prompt.text}</span>
        {(showHow || prompt.beyond) && (
          <span className="text-muted-foreground mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-[11.5px]">
            {prompt.beyond && <BeyondBadge />}
            {showHow && <span>{prompt.how}</span>}
          </span>
        )}
      </span>
      <ArrowRightIcon className="text-brand mt-0.5 size-3.5 shrink-0 opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100" />
    </button>
  );
}
