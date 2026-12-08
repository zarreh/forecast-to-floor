import { SparklesIcon } from "lucide-react";

import { cn } from "@/lib/utils";

import { useChat } from "./runtime";

/** "Ask about this": sends a question built from what the card shows to the Floor Analyst. */
export function AskButton({ prompt, label = "Ask AI", className }: { prompt: string; label?: string; className?: string }) {
  const { ask } = useChat();
  return (
    <button
      type="button"
      onClick={() => ask(prompt)}
      title={`Ask the Floor Analyst: “${prompt}”`}
      aria-label={`Ask the Floor Analyst: ${prompt}`}
      className={cn(
        "border-primary/30 bg-primary-soft text-brand hover:border-primary/60 inline-flex h-9 shrink-0 cursor-pointer items-center gap-1.5 rounded-full border px-3 text-xs font-semibold transition-colors md:h-7 md:px-2.5",
        className,
      )}
    >
      <SparklesIcon className="size-3.5" />
      {label}
    </button>
  );
}
