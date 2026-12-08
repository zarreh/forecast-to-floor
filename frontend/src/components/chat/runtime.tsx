import { HttpAgent } from "@ag-ui/client";
import {
  AssistantRuntimeProvider,
  type ExportedMessageRepository,
  fromThreadMessageLike,
  type ThreadHistoryAdapter,
  useAui,
  useAuiState,
} from "@assistant-ui/react";
import { fromAgUiMessages, useAgUiRuntime } from "@assistant-ui/react-ag-ui";
import { createContext, type ReactNode, useCallback, useContext, useEffect, useId, useMemo, useRef, useState } from "react";

import { useToast } from "@/components/ui/toast";
import { api, ApiError } from "@/lib/api";
import { useRouter } from "@/lib/router";
import { MD, useMediaQuery } from "@/lib/useMediaQuery";

import { toWireMessages } from "./history";
import { contextItems, type Selection, type ViewEntry } from "./pageContext";

const THREAD_KEY = "f2f-thread-id";
const OPEN_KEY = "f2f-chat-open";

// One turn streams as several assistant records (each tool call, then the answer); show it as one message.
const JOIN = { joinAdjacentAssistantMessages: true, showThinking: false } as const;

function storedThreadId(): string {
  try {
    const id = localStorage.getItem(THREAD_KEY);
    if (id) return id;
  } catch {
    /* ignore */
  }
  return newId();
}

function newId(): string {
  const id = crypto.randomUUID();
  try {
    localStorage.setItem(THREAD_KEY, id);
  } catch {
    /* ignore */
  }
  return id;
}

/** Restores the conversation from the server checkpoint after a reload. New messages are stored server-side. */
function historyAdapter(threadId: string): ThreadHistoryAdapter {
  return {
    async load() {
      let messages;
      try {
        messages = await api.thread(threadId);
      } catch {
        return { messages: [] };
      }
      const likes = fromAgUiMessages(toWireMessages(messages), JOIN);
      const complete = { type: "complete", reason: "unknown" } as const;
      const repo: ExportedMessageRepository = { messages: [] };
      let parentId: string | null = null;
      likes.forEach((like, i) => {
        const message = fromThreadMessageLike(like, `${threadId}-${i}`, complete);
        repo.messages.push({ message, parentId });
        parentId = message.id;
      });
      repo.headId = parentId;
      return repo;
    },
    async append() {
      /* the backend checkpoints every turn */
    },
  };
}

/** A readable message for a failed run (HttpAgent attaches status and the JSON body). */
export function runErrorMessage(e: unknown): { title: string; body?: string } {
  const err = e as { status?: number; payload?: unknown; message?: string };
  const detail =
    err.payload && typeof err.payload === "object" && "detail" in err.payload
      ? String((err.payload as { detail: unknown }).detail)
      : undefined;
  if (err.status === 429) return { title: "Slow down a little", body: detail ?? "The analyst's rate limit was reached. Try again shortly." };
  if (err.status === 409) return { title: "Still answering", body: detail ?? "Wait for the current answer to finish." };
  if (err.status === 422) return { title: "Can't send that", body: detail };
  if (e instanceof ApiError) return { title: "Request failed", body: e.message };
  return { title: "The analyst stopped with an error", body: err.message };
}

interface ChatContextValue {
  /** The side panel (tablet and desktop pages; the Ask AI page and phones host the chat in the page instead). */
  open: boolean;
  setOpen: (open: boolean) => void;
  threadId: string;
  newChat: () => void;
  /** Show the analyst and send a question (refused while an answer is running). */
  ask: (question: string) => void;
  /** Show the analyst where it lives on this screen and focus the composer. */
  openAnalyst: () => void;
  running: boolean;
  /** Bumped to ask the composer to take focus. */
  focusTick: number;
  /** The prompt gallery sheet (phones and narrow windows on the Ask AI page). */
  galleryOpen: boolean;
  setGalleryOpen: (open: boolean) => void;
  panelHost: HTMLElement | null;
  setPanelHost: (el: HTMLElement | null) => void;
  pageHost: HTMLElement | null;
  setPageHost: (el: HTMLElement | null) => void;
  /** What the user is looking at, as published by pages with useAnalystView. */
  view: readonly ViewEntry[];
}

const ChatContext = createContext<ChatContextValue | null>(null);
const PublishContext = createContext<(id: string, entry: ViewEntry | null) => void>(() => {});
const ViewRefContext = createContext<{ current: ViewEntry[] }>({ current: [] });

export function useChat(): ChatContextValue {
  const ctx = useContext(ChatContext);
  if (!ctx) throw new Error("useChat outside ChatProvider");
  return ctx;
}

/** Publish what this page or card shows, so the analyst can resolve "this" and "here". Removed on unmount. */
export function useAnalystView(page: string, selection?: Selection, label?: string): void {
  const publish = useContext(PublishContext);
  const id = useId();
  const key = JSON.stringify([page, label ?? null, selection ?? null]);
  useEffect(() => {
    const [p, l, s] = JSON.parse(key) as [string, string | null, Selection | null];
    publish(id, { page: p, label: l ?? undefined, selection: s ?? undefined });
    return () => publish(id, null);
  }, [publish, id, key]);
}

/** Connects the app (outside the keyed runtime) with the runtime: questions in, running state out. */
class Bridge {
  private send: ((q: string) => void) | null = null;
  private pending: string | null = null;
  readonly setRunning: (r: boolean) => void;
  constructor(setRunning: (r: boolean) => void) {
    this.setRunning = setRunning;
  }
  register(send: (q: string) => void): () => void {
    this.send = send;
    if (this.pending !== null) {
      const q = this.pending;
      this.pending = null;
      send(q);
    }
    return () => {
      if (this.send === send) this.send = null;
    };
  }
  push(q: string): void {
    if (this.send) this.send(q);
    else this.pending = q;
  }
}

const BridgeContext = createContext<Bridge | null>(null);

/** Inside the runtime: lets the rest of the app send questions and see whether an answer is running. */
function RuntimeBridge() {
  const aui = useAui();
  const bridge = useContext(BridgeContext);
  const running = useAuiState((s) => s.thread.isRunning);
  useEffect(() => {
    if (!bridge) return;
    return bridge.register((q) => aui.thread().append(q));
  }, [aui, bridge]);
  useEffect(() => bridge?.setRunning(running), [bridge, running]);
  return null;
}

/** The AG-UI runtime for the current thread; remounted (fresh state) on "New chat". */
export function ChatRuntime({ children }: { children: ReactNode }) {
  const { threadId } = useChat();
  return (
    <Runtime key={threadId} threadId={threadId}>
      <RuntimeBridge />
      {children}
    </Runtime>
  );
}

function Runtime({ threadId, children }: { threadId: string; children: ReactNode }) {
  const toast = useToast();
  const view = useContext(ViewRefContext);
  const agent = useMemo(() => new HttpAgent({ url: "/api/agent", threadId, headers: { Accept: "text/event-stream" } }), [threadId]);
  const history = useMemo(() => historyAdapter(threadId), [threadId]);
  const runtime = useAgUiRuntime({
    agent,
    ...JOIN,
    joinStrategy: "concat-content",
    adapters: { history },
    // Read when each run starts, so a question carries the view it was asked from.
    getRunContext: () => contextItems(view.current),
    onError: (e) => {
      console.error(e);
      toast({ tone: "error", ...runErrorMessage(e) });
    },
  });
  return <AssistantRuntimeProvider runtime={runtime}>{children}</AssistantRuntimeProvider>;
}

const isTyping = (t: EventTarget | null) =>
  t instanceof HTMLElement && (t.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(t.tagName));

export function ChatProvider({ children }: { children: ReactNode }) {
  const toast = useToast();
  const { route, navigate } = useRouter();
  const wide = useMediaQuery(MD);
  const [threadId, setThreadId] = useState(storedThreadId);
  const [running, setRunning] = useState(false);
  const [focusTick, setFocusTick] = useState(0);
  const [galleryOpen, setGalleryOpen] = useState(false);
  const [panelHost, setPanelHost] = useState<HTMLElement | null>(null);
  const [pageHost, setPageHost] = useState<HTMLElement | null>(null);
  const [views, setViews] = useState<ReadonlyMap<string, ViewEntry>>(() => new Map());
  const [open, setOpenState] = useState(() => {
    try {
      return localStorage.getItem(OPEN_KEY) === "1";
    } catch {
      return false;
    }
  });
  const [bridge] = useState(() => new Bridge(setRunning));
  const setOpen = useCallback((v: boolean) => {
    setOpenState(v);
    try {
      localStorage.setItem(OPEN_KEY, v ? "1" : "0");
    } catch {
      /* ignore */
    }
  }, []);
  const newChat = useCallback(() => {
    setRunning(false);
    setThreadId(newId());
  }, []);

  const publish = useCallback((id: string, entry: ViewEntry | null) => {
    setViews((prev) => {
      const next = new Map(prev);
      if (entry) next.set(id, entry);
      else next.delete(id);
      return next;
    });
  }, []);
  // Page-wide entries first (child effects publish before their page's).
  const view = useMemo(() => [...views.values()].sort((a, b) => Number(!!a.label) - Number(!!b.label)), [views]);
  const viewRef = useRef<ViewEntry[]>([]);
  useEffect(() => {
    viewRef.current = view;
  }, [view]);

  /** Phones get the full-screen Ask AI page (so Back works); wider screens the side panel, unless already on the page. */
  const reveal = useCallback(() => {
    if (!wide) {
      if (route !== "/analyst") navigate("/analyst");
    } else if (route !== "/analyst") setOpen(true);
  }, [wide, route, navigate, setOpen]);
  const ask = useCallback(
    (question: string) => {
      reveal();
      if (running) {
        toast({ tone: "info", title: "The analyst is still answering", body: "Try again when the current answer is done." });
        return;
      }
      setGalleryOpen(false);
      bridge.push(question);
    },
    [bridge, running, reveal, toast],
  );
  const openAnalyst = useCallback(() => {
    reveal();
    setFocusTick((t) => t + 1);
  }, [reveal]);

  // Ctrl/Cmd+K anywhere, or "/" outside a text field, opens the analyst.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const combo = (e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k";
      const slash = e.key === "/" && !e.ctrlKey && !e.metaKey && !e.altKey && !isTyping(e.target);
      if (!combo && !slash) return;
      e.preventDefault();
      openAnalyst();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [openAnalyst]);

  const value = useMemo(
    () => ({
      open,
      setOpen,
      threadId,
      newChat,
      ask,
      openAnalyst,
      running,
      focusTick,
      galleryOpen,
      setGalleryOpen,
      panelHost,
      setPanelHost,
      pageHost,
      setPageHost,
      view,
    }),
    [open, setOpen, threadId, newChat, ask, openAnalyst, running, focusTick, galleryOpen, panelHost, pageHost, view],
  );
  return (
    <ChatContext.Provider value={value}>
      <PublishContext.Provider value={publish}>
        <ViewRefContext.Provider value={viewRef}>
          <BridgeContext.Provider value={bridge}>{children}</BridgeContext.Provider>
        </ViewRefContext.Provider>
      </PublishContext.Provider>
    </ChatContext.Provider>
  );
}
