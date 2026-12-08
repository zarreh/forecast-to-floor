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
import { ArrowDownIcon, ArrowRightIcon, ArrowUpIcon, CornerDownRightIcon, EyeIcon, SparklesIcon, SquareIcon, TriangleAlertIcon } from "lucide-react";
import { type RefObject, useEffect, useMemo, useRef } from "react";

import { Skeleton } from "@/components/ui/skeleton";
import { useHealth } from "@/lib/queries";
import { useRouter } from "@/lib/router";
import { cn } from "@/lib/utils";

import { followUps } from "./followUps";
import { MarkdownText } from "./MarkdownText";
import { privacyNote } from "./privacy";
import { contextSummary } from "./pageContext";
import { PromptButton } from "./PromptButton";
import { PROMPTS, promptsFor } from "./prompts";
import { useChat } from "./runtime";
import { Step, Steps } from "./Steps";
import { ToolVisual } from "./ToolVisual";
import { toVisual, type Visual } from "./toolVisual";

const isNewChat = (s: AssistantState) => s.thread.messages.length === 0 && !s.thread.isLoading;
const isHistoryLoading = (s: AssistantState) => s.thread.messages.length === 0 && s.thread.isLoading;

const toSteps = groupPartByType({ "tool-call": ["group-steps"] });

function Welcome() {
  const aui = useAui();
  const { route, navigate } = useRouter();
  const { setGalleryOpen } = useChat();
  const prompts = promptsFor(route);
  const onPage = route === "/analyst";
  return (
    <div className="animate-fade-in-up mx-auto flex w-full max-w-3xl flex-col gap-4 py-5">
      <div className="flex flex-col items-center text-center">
        <span className="bg-primary-soft text-brand mb-3 grid size-11 place-items-center rounded-2xl">
          <SparklesIcon className="size-5" />
        </span>
        <h2 className="text-lg font-semibold tracking-tight">Ask the Floor Analyst</h2>
        <p className="text-muted-foreground mt-1 max-w-md text-[13px] leading-relaxed">
          An AI agent that answers with tool calls on the project database: charts, tables, read-only SQL and live
          staffing re-plans. Try a question the dashboard doesn&apos;t show.
        </p>
      </div>
      <div className="flex flex-col gap-1.5">
        {prompts.map((p) => (
          <PromptButton key={p.id} prompt={p} onClick={() => aui.thread().append(p.text)} />
        ))}
      </div>
      <button
        type="button"
        onClick={() => (onPage ? setGalleryOpen(true) : navigate("/analyst"))}
        className={cn("text-brand inline-flex cursor-pointer items-center justify-center gap-1 self-center text-[12.5px] font-medium hover:underline", onPage && "@5xl/main:hidden")}
      >
        See all {PROMPTS.length} prompts <ArrowRightIcon className="size-3.5" />
      </button>
    </div>
  );
}

function HistorySkeleton() {
  return (
    <div role="status" className="mx-auto flex w-full max-w-3xl flex-col gap-5 py-6">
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
      <div className="bg-primary text-primary-foreground max-w-[85%] rounded-2xl rounded-br-sm px-3.5 py-2 text-[13.5px] leading-relaxed break-words shadow-card">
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
      const visual = toVisual(part.toolName, part.result, part.args);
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

/** Next questions under the latest finished answer, from the tools it used. */
function FollowUps() {
  const aui = useAui();
  const show = useAuiState((s) => s.message.isLast && !s.thread.isRunning);
  const content = useAuiState((s) => s.message.content);
  const messages = useAuiState((s) => s.thread.messages);
  const suggestions = useMemo(() => {
    if (!show) return [];
    const calls = content.flatMap((p) => (p.type === "tool-call" ? [{ toolName: p.toolName, args: p.args }] : []));
    const lastUser = [...messages].reverse().find((m) => m.role === "user");
    const asked = lastUser?.content.map((p) => (p.type === "text" ? p.text : "")).join(" ") ?? "";
    return followUps(calls, asked);
  }, [show, content, messages]);
  if (!suggestions.length) return null;
  return (
    <div className="animate-fade-in-up flex flex-col gap-1.5 pt-1" aria-label="Suggested follow-ups">
      <p className="text-muted-foreground text-[11px] font-semibold tracking-[0.06em] uppercase">Ask next</p>
      {suggestions.map((q) => (
        <button
          key={q}
          type="button"
          onClick={() => aui.thread().append(q)}
          className="hover:border-primary/50 hover:bg-primary-soft group flex cursor-pointer items-start gap-2 rounded-lg border px-2.5 py-1.5 text-start text-[12.5px] transition-colors"
        >
          <CornerDownRightIcon className="text-brand mt-0.5 size-3.5 shrink-0" />
          {q}
        </button>
      ))}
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
      <FollowUps />
    </MessagePrimitive.Root>
  );
}

/** Focus requests already served, so remounting the thread (e.g. moving to the Ask AI page) doesn't steal focus. */
let servedFocus = 0;

function Composer() {
  const running = useAuiState((s) => s.thread.isRunning);
  const { focusTick, view } = useChat();
  const input = useRef<HTMLTextAreaElement>(null);
  const seeing = contextSummary(view);
  useEffect(() => {
    if (focusTick <= servedFocus) return;
    servedFocus = focusTick;
    input.current?.focus();
  }, [focusTick]);
  return (
    <>
      {seeing && (
        <p className="text-muted-foreground flex items-center gap-1.5 px-1 text-[11px]" title="The analyst gets this page and selection as context, so you can ask about 'this'.">
          <EyeIcon className="size-3 shrink-0" />
          <span className="truncate">
            Sees: <span className="text-foreground font-medium">{seeing}</span>
          </span>
        </p>
      )}
      <ComposerShell running={running} input={input} />
    </>
  );
}

function ComposerShell({ running, input }: { running: boolean; input: RefObject<HTMLTextAreaElement | null> }) {
  return (
    <ComposerPrimitive.Root
      className={cn(
        "bg-card focus-within:border-primary/50 focus-within:ring-primary/15 flex items-end gap-2 rounded-xl border p-1.5 shadow-card transition-shadow focus-within:ring-4",
        running && "opacity-90",
      )}
    >
      <ComposerPrimitive.Input
        ref={input}
        rows={1}
        disabled={running}
        placeholder={running ? "The analyst is answering…" : "Ask the Floor Analyst…"}
        aria-label="Your question"
        className="placeholder:text-muted-foreground max-h-36 min-h-9 flex-1 resize-none bg-transparent px-2.5 py-2 text-base outline-none disabled:cursor-not-allowed md:text-[13.5px]"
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

function PrivacyNote() {
  const health = useHealth();
  return <p className="text-muted-foreground px-1 text-center text-[11px] leading-4">{privacyNote(health.data?.agent)}</p>;
}

export function Thread() {
  return (
    <ThreadPrimitive.Root className="flex h-full min-h-0 flex-1 flex-col">
      <ThreadPrimitive.Viewport className="relative flex min-h-0 flex-1 flex-col overflow-y-auto px-4">
        <AuiIf condition={isNewChat}>
          <Welcome />
        </AuiIf>
        <AuiIf condition={isHistoryLoading}>
          <HistorySkeleton />
        </AuiIf>
        <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 py-4 empty:hidden">
          <ThreadPrimitive.Messages>
            {({ message }) => (message.role === "user" ? <UserMessage /> : <AssistantMessage />)}
          </ThreadPrimitive.Messages>
        </div>
        <ThreadPrimitive.ViewportFooter className="bg-card sticky bottom-0 mx-auto mt-auto flex w-full max-w-3xl flex-col gap-2 pt-2 pb-3">
          <ThreadPrimitive.ScrollToBottom
            aria-label="Scroll to the latest"
            className="bg-card text-muted-foreground hover:text-foreground absolute -top-10 left-1/2 grid size-8 -translate-x-1/2 cursor-pointer place-items-center rounded-full border shadow-pop disabled:invisible"
          >
            <ArrowDownIcon className="size-4" />
          </ThreadPrimitive.ScrollToBottom>
          <Composer />
          <PrivacyNote />
        </ThreadPrimitive.ViewportFooter>
      </ThreadPrimitive.Viewport>
    </ThreadPrimitive.Root>
  );
}
