import {
  type AssistantState,
  AuiIf,
  ComposerPrimitive,
  groupPartByType,
  MessagePrimitive,
  ThreadPrimitive,
  useAui,
  useAuiState,
} from "@assistant-ui/react";
import { ArrowDownIcon, ArrowUpIcon, SparklesIcon, SquareIcon, TriangleAlertIcon } from "lucide-react";
import { useMemo } from "react";

import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

import { MarkdownText } from "./MarkdownText";
import { Step, Steps } from "./Steps";
import { ToolVisual } from "./ToolVisual";
import { toVisual, type Visual } from "./toolVisual";

export const SUGGESTED_QUESTIONS = [
  "Which model family won the backtests?",
  "How do LightGBM and TFT compare on holidays?",
  "What does the forecast look like for Munich?",
  "What happens to staffing cost if demand is 10% higher in Prague?",
];

const isNewChat = (s: AssistantState) => s.thread.messages.length === 0 && !s.thread.isLoading;
const isHistoryLoading = (s: AssistantState) => s.thread.messages.length === 0 && s.thread.isLoading;

const toSteps = groupPartByType({ "tool-call": ["group-steps"] });

function Welcome() {
  const aui = useAui();
  return (
    <div className="animate-fade-in-up flex flex-col gap-5 py-6">
      <div className="space-y-2">
        <span className="bg-primary-soft text-primary grid size-10 place-items-center rounded-xl">
          <SparklesIcon className="size-5" />
        </span>
        <h2 className="text-lg font-semibold tracking-tight">Floor Analyst</h2>
        <p className="text-muted-foreground text-[13.5px] leading-relaxed">
          Ask about order history, the backtests, the test-period forecast or the staffing plans. Every number comes
          from a tool call on the project database, shown inline as a table or chart.
        </p>
      </div>
      <div className="flex flex-col gap-2">
        <p className="text-muted-foreground text-[11px] font-semibold tracking-wider uppercase">Try asking</p>
        {SUGGESTED_QUESTIONS.map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => aui.thread().append(q)}
            className="bg-card hover:border-primary/40 hover:bg-primary-soft/40 cursor-pointer rounded-lg border px-3 py-2.5 text-left text-[13px] shadow-card transition-colors"
          >
            {q}
          </button>
        ))}
      </div>
    </div>
  );
}

function HistorySkeleton() {
  return (
    <div role="status" className="flex flex-col gap-5 py-6">
      <span className="sr-only">Loading the conversation</span>
      <Skeleton className="ml-auto h-9 w-3/5 rounded-2xl" />
      <Skeleton className="h-8 w-2/5" />
      <Skeleton className="h-40 w-full rounded-lg" />
      <div className="space-y-2">
        <Skeleton className="h-3.5 w-11/12" />
        <Skeleton className="h-3.5 w-3/5" />
      </div>
    </div>
  );
}

function UserMessage() {
  return (
    <MessagePrimitive.Root className="animate-fade-in-up flex justify-end">
      <div className="bg-primary text-primary-foreground max-w-[85%] rounded-2xl rounded-br-md px-3.5 py-2 text-[13.5px] leading-relaxed break-words shadow-card">
        <MessagePrimitive.Parts />
      </div>
    </MessagePrimitive.Root>
  );
}

/** The visuals of the answer's finished tool calls, in call order. */
function Visuals() {
  const content = useAuiState((s) => s.message.content);
  const visuals = useMemo(() => {
    const out: { id: string; visual: Visual }[] = [];
    for (const part of content) {
      if (part.type !== "tool-call" || part.result === undefined) continue;
      const visual = toVisual(part.toolName, part.result);
      if (visual) out.push({ id: part.toolCallId, visual });
    }
    return out;
  }, [content]);
  if (!visuals.length) return null;
  return (
    <div className="flex flex-col gap-3">
      {visuals.map(({ id, visual }) => (
        <ToolVisual key={id} visual={visual} />
      ))}
    </div>
  );
}

function Thinking() {
  const show = useAuiState(
    (s) =>
      s.message.status?.type === "running" &&
      !s.message.content.some((p) => p.type === "tool-call" || (p.type === "text" && p.text.trim() !== "")),
  );
  if (!show) return null;
  return (
    <div role="status" className="text-muted-foreground flex items-center gap-2 text-[13px]">
      <span className="flex gap-1">
        {[0, 150, 300].map((d) => (
          <span key={d} className="bg-primary/60 size-1.5 animate-bounce rounded-full" style={{ animationDelay: `${d}ms` }} />
        ))}
      </span>
      Thinking…
    </div>
  );
}

function AssistantMessage() {
  return (
    <MessagePrimitive.Root className="animate-fade-in-up flex flex-col gap-3 text-[13.5px] break-words">
      <MessagePrimitive.GroupedParts groupBy={toSteps} indicator="never">
        {({ part, children }) => {
          if (part.type === "group-steps") return <Steps count={part.indices.length}>{children}</Steps>;
          if (part.type === "tool-call") return <Step toolName={part.toolName} status={part.status} isError={part.isError} />;
          return <></>;
        }}
      </MessagePrimitive.GroupedParts>
      <Thinking />
      <Visuals />
      <MessagePrimitive.Parts components={{ Text: MarkdownText, tools: { Override: () => null } }} />
      <MessagePrimitive.Error>
        <p className="border-danger/30 bg-danger-soft text-danger flex items-center gap-2 rounded-lg border px-3 py-2 text-[12.5px]">
          <TriangleAlertIcon className="size-4 shrink-0" />
          The answer stopped with an error. Try again in a moment.
        </p>
      </MessagePrimitive.Error>
    </MessagePrimitive.Root>
  );
}

function Composer() {
  const running = useAuiState((s) => s.thread.isRunning);
  return (
    <ComposerPrimitive.Root
      className={cn(
        "bg-card focus-within:border-primary/50 focus-within:ring-primary/15 flex items-end gap-2 rounded-xl border p-1.5 shadow-card transition-shadow focus-within:ring-4",
        running && "opacity-90",
      )}
    >
      <ComposerPrimitive.Input
        rows={1}
        disabled={running}
        placeholder={running ? "The analyst is answering…" : "Ask about forecasts, models or staffing"}
        aria-label="Your question"
        className="placeholder:text-muted-foreground max-h-36 min-h-9 flex-1 resize-none bg-transparent px-2.5 py-2 text-[13.5px] outline-none disabled:cursor-not-allowed"
      />
      <AuiIf condition={(s) => !s.thread.isRunning}>
        <ComposerPrimitive.Send
          aria-label="Send"
          className="bg-primary text-primary-foreground grid size-9 shrink-0 cursor-pointer place-items-center rounded-lg transition-opacity disabled:cursor-not-allowed disabled:opacity-40"
        >
          <ArrowUpIcon className="size-4" />
        </ComposerPrimitive.Send>
      </AuiIf>
      <AuiIf condition={(s) => s.thread.isRunning}>
        <ComposerPrimitive.Cancel
          aria-label="Stop"
          className="bg-foreground text-background grid size-9 shrink-0 cursor-pointer place-items-center rounded-lg"
        >
          <SquareIcon className="size-3.5 fill-current" />
        </ComposerPrimitive.Cancel>
      </AuiIf>
    </ComposerPrimitive.Root>
  );
}

export function Thread() {
  return (
    <ThreadPrimitive.Root className="flex h-full min-h-0 flex-col">
      <ThreadPrimitive.Viewport className="relative flex min-h-0 flex-1 flex-col overflow-y-auto px-4">
        <AuiIf condition={isNewChat}>
          <Welcome />
        </AuiIf>
        <AuiIf condition={isHistoryLoading}>
          <HistorySkeleton />
        </AuiIf>
        <div className="flex flex-col gap-6 py-4 empty:hidden">
          <ThreadPrimitive.Messages>
            {({ message }) => (message.role === "user" ? <UserMessage /> : <AssistantMessage />)}
          </ThreadPrimitive.Messages>
        </div>
        <ThreadPrimitive.ViewportFooter className="bg-card sticky bottom-0 mt-auto flex flex-col gap-2 pt-2 pb-3">
          <ThreadPrimitive.ScrollToBottom
            aria-label="Scroll to the latest"
            className="bg-card text-muted-foreground hover:text-foreground absolute -top-10 left-1/2 grid size-8 -translate-x-1/2 cursor-pointer place-items-center rounded-full border shadow-pop disabled:invisible"
          >
            <ArrowDownIcon className="size-4" />
          </ThreadPrimitive.ScrollToBottom>
          <Composer />
          <p className="text-muted-foreground px-1 text-center text-[11px] leading-4">
            Answers come from tool calls on the project database; staffing costs use synthetic assumptions.
          </p>
        </ThreadPrimitive.ViewportFooter>
      </ThreadPrimitive.Viewport>
    </ThreadPrimitive.Root>
  );
}
