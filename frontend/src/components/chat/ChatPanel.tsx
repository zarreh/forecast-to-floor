import { SquarePenIcon, SparklesIcon, XIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

import { ChatRuntime, useChat } from "./runtime";
import { Thread } from "./Thread";

/** The Floor Analyst: a docked right column on wide screens, a drawer or full-screen sheet on smaller ones. Always
 * mounted, so the conversation survives closing the panel and navigating between pages. */
export function ChatPanel() {
  const { open, setOpen, newChat, running } = useChat();
  return (
    <aside
      aria-label="Floor Analyst chat"
      aria-hidden={!open}
      inert={!open}
      className={cn(
        "bg-card z-40 flex min-h-0 flex-col",
        // A full-screen sheet on phones, a drawer over the page on tablets, a docked column on wide screens.
        "fixed inset-y-0 right-0 w-full sm:w-[420px] sm:border-l sm:shadow-pop",
        "xl:static xl:z-auto xl:h-full xl:shrink-0 xl:shadow-none",
        open ? "flex" : "hidden",
      )}
    >
      <header className="flex h-14 shrink-0 items-center gap-2 border-b px-3">
        <span className="bg-primary-soft text-primary grid size-7 place-items-center rounded-lg">
          <SparklesIcon className="size-4" />
        </span>
        <div className="min-w-0 flex-1">
          <h2 className="text-sm leading-tight font-semibold">Floor Analyst</h2>
          <p className="text-muted-foreground truncate text-[11px] leading-tight">
            {running ? "Answering…" : "LangGraph agent · AG-UI stream"}
          </p>
        </div>
        <Button variant="ghost" size="sm" onClick={newChat} disabled={running} title="Start a new conversation">
          <SquarePenIcon /> New chat
        </Button>
        <Button variant="ghost" size="icon-sm" aria-label="Close chat" onClick={() => setOpen(false)}>
          <XIcon />
        </Button>
      </header>
      <div className="min-h-0 flex-1">
        <ChatRuntime>
          <Thread />
        </ChatRuntime>
      </div>
    </aside>
  );
}
