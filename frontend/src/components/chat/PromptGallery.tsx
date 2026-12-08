import { useState } from "react";

import { Switch } from "@/components/ui/controls";
import { cn } from "@/lib/utils";

import { PromptButton } from "./PromptButton";
import { CATEGORIES, CATEGORY_ORDER, type PromptCategory, PROMPTS } from "./prompts";

/** Every ready-made prompt, filterable by area and by "not on the dashboard". */
export function PromptGallery({ onPick }: { onPick: (text: string) => void }) {
  const [category, setCategory] = useState<PromptCategory | "all">("all");
  const [beyondOnly, setBeyondOnly] = useState(false);
  const list = PROMPTS.filter((p) => (category === "all" || p.category === category) && (!beyondOnly || p.beyond));
  const nBeyond = PROMPTS.filter((p) => p.beyond).length;
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter prompts by area">
        {(["all", ...CATEGORY_ORDER] as const).map((c) => {
          const Icon = c === "all" ? null : CATEGORIES[c].Icon;
          return (
            <button
              key={c}
              type="button"
              aria-pressed={category === c}
              onClick={() => setCategory(c)}
              className={cn(
                "inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-full border px-3 text-xs font-medium",
                category === c ? "border-primary/40 bg-primary-soft text-brand" : "text-muted-foreground hover:text-foreground",
              )}
            >
              {Icon && <Icon className="size-3.5" />}
              {c === "all" ? `All (${PROMPTS.length})` : CATEGORIES[c].label}
            </button>
          );
        })}
      </div>
      <Switch checked={beyondOnly} onChange={setBeyondOnly} label={`Only answers not on the dashboard (${nBeyond})`} />
      <div className="flex flex-col gap-1.5">
        {list.map((p) => (
          <PromptButton key={p.id} prompt={p} showHow onClick={() => onPick(p.text)} />
        ))}
      </div>
    </div>
  );
}
