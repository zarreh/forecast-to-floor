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
import { createContext, type ReactNode, useCallback, useContext, useEffect, useMemo, useState } from "react";

import { useToast } from "@/components/ui/toast";
import { api, ApiError } from "@/lib/api";

import { toWireMessages } from "./history";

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
  open: boolean;
  setOpen: (open: boolean) => void;
  threadId: string;
  newChat: () => void;
  /** Open the panel and send a question (refused while an answer is running). */
  ask: (question: string) => void;
  running: boolean;
}

const ChatContext = createContext<ChatContextValue | null>(null);

export function useChat(): ChatContextValue {
  const ctx = useContext(ChatContext);
  if (!ctx) throw new Error("useChat outside ChatProvider");
  return ctx;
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
  const agent = useMemo(() => new HttpAgent({ url: "/api/agent", threadId, headers: { Accept: "text/event-stream" } }), [threadId]);
  const history = useMemo(() => historyAdapter(threadId), [threadId]);
  const runtime = useAgUiRuntime({
    agent,
    ...JOIN,
    joinStrategy: "concat-content",
    adapters: { history },
    onError: (e) => {
      console.error(e);
      toast({ tone: "error", ...runErrorMessage(e) });
    },
  });
  return <AssistantRuntimeProvider runtime={runtime}>{children}</AssistantRuntimeProvider>;
}

export function ChatProvider({ children }: { children: ReactNode }) {
  const toast = useToast();
  const [threadId, setThreadId] = useState(storedThreadId);
  const [running, setRunning] = useState(false);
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
  const ask = useCallback(
    (question: string) => {
      setOpen(true);
      if (running) {
        toast({ tone: "info", title: "The analyst is still answering", body: "Try again when the current answer is done." });
        return;
      }
      bridge.push(question);
    },
    [bridge, running, setOpen, toast],
  );
  const value = useMemo(
    () => ({ open, setOpen, threadId, newChat, ask, running }),
    [open, setOpen, threadId, newChat, ask, running],
  );
  return (
    <ChatContext.Provider value={value}>
      <BridgeContext.Provider value={bridge}>{children}</BridgeContext.Provider>
    </ChatContext.Provider>
  );
}
