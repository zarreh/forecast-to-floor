import { Maximize2Icon, SquarePenIcon, SparklesIcon, XIcon } from "lucide-react";
import { type KeyboardEvent, type PointerEvent, useEffect, useState } from "react";
import { createPortal } from "react-dom";

import { Button } from "@/components/ui/button";
import { chatLimits, clampWidth, widthForKey } from "@/lib/resize";
import { useRouter } from "@/lib/router";
import { MD, useMediaQuery, useViewportWidth, XL } from "@/lib/useMediaQuery";
import { cn } from "@/lib/utils";

import { ChatRuntime, useChat } from "./runtime";
import { Thread } from "./Thread";

const WIDTH_KEY = "f2f-chat-width";

function storedWidth(): number {
  try {
    return Number(localStorage.getItem(WIDTH_KEY)) || 0;
  } catch {
    return 0;
  }
}

/** The panel's width: remembered across visits, clamped to the current viewport. */
function useChatWidth() {
  const limits = chatLimits(useViewportWidth());
  const [stored, setStored] = useState(storedWidth);
  useEffect(() => {
    if (!stored) return;
    try {
      localStorage.setItem(WIDTH_KEY, String(stored));
    } catch {
      /* ignore */
    }
  }, [stored]);
  return { width: clampWidth(stored || limits.def, limits), limits, setWidth: setStored };
}

/** The Floor Analyst beside the page: a docked, resizable column on wide screens and a resizable drawer over the
 * page on tablets. Phones and the Ask AI page host the chat in the page instead (see ChatHost). */
export function ChatPanel() {
  const { open, setOpen, newChat, running, setPanelHost } = useChat();
  const { route, navigate } = useRouter();
  const docked = useMediaQuery(XL);
  const { width, limits, setWidth } = useChatWidth();
  const [dragging, setDragging] = useState(false);
  const show = open && route !== "/analyst";

  useEffect(() => {
    if (!show || docked) return;
    const onKey = (e: globalThis.KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [show, docked, setOpen]);

  const drag = (e: PointerEvent<HTMLDivElement>) => {
    if (!e.currentTarget.hasPointerCapture(e.pointerId)) return;
    const right = e.currentTarget.parentElement?.getBoundingClientRect().right ?? window.innerWidth;
    setWidth(clampWidth(right - e.clientX, limits));
  };
  const key = (e: KeyboardEvent<HTMLDivElement>) => {
    const next = widthForKey(e.key, width, limits);
    if (next === null) return;
    e.preventDefault();
    setWidth(next);
  };

  return (
    <>
      {show && !docked && (
        <button
          type="button"
          tabIndex={-1}
          aria-label="Close the analyst"
          className="fixed inset-0 z-30 hidden cursor-default bg-black/30 md:block xl:hidden"
          onClick={() => setOpen(false)}
        />
      )}
      <aside
        aria-label="Floor Analyst chat"
        aria-hidden={!show}
        inert={!show}
        style={{ width }}
        className={cn(
          "bg-card z-40 min-h-0 flex-col border-l",
          "shadow-pop fixed inset-y-0 right-0",
          "xl:relative xl:inset-auto xl:z-auto xl:h-full xl:shrink-0 xl:shadow-none",
          show ? "hidden md:flex" : "hidden",
          dragging && "select-none",
        )}
      >
        <div
          role="separator"
          aria-orientation="vertical"
          aria-label="Resize the analyst panel"
          aria-valuenow={width}
          aria-valuemin={limits.min}
          aria-valuemax={limits.max}
          tabIndex={0}
          title="Drag to resize · double-click to reset"
          className={cn(
            "group absolute inset-y-0 -left-1.5 z-10 flex w-3 cursor-col-resize touch-none justify-center outline-none",
            "focus-visible:[&>span]:bg-primary hover:[&>span]:bg-primary/60",
            dragging && "[&>span]:bg-primary",
          )}
          onPointerDown={(e) => {
            e.preventDefault();
            e.currentTarget.setPointerCapture(e.pointerId);
            setDragging(true);
          }}
          onPointerMove={drag}
          onPointerUp={() => setDragging(false)}
          onPointerCancel={() => setDragging(false)}
          onKeyDown={key}
          onDoubleClick={() => setWidth(limits.def)}
        >
          <span aria-hidden className="h-full w-[3px] rounded-full transition-colors" />
        </div>
        <header className="flex h-14 shrink-0 items-center gap-2 border-b px-3">
          <span className="bg-primary-soft text-brand grid size-7 shrink-0 place-items-center rounded-lg">
            <SparklesIcon className="size-4" />
          </span>
          <div className="min-w-0 flex-1">
            <h2 className="text-sm leading-tight font-semibold">Floor Analyst</h2>
            <p className="text-muted-foreground truncate text-[11px] leading-tight">
              {running ? "Answering…" : "AI agent · 12 database tools"}
            </p>
          </div>
          <Button variant="ghost" size={width < 400 ? "icon-sm" : "sm"} onClick={newChat} disabled={running} title="Start a new conversation" aria-label="New chat">
            <SquarePenIcon /> {width >= 400 && "New chat"}
          </Button>
          <Button variant="ghost" size="icon-sm" aria-label="Open the full Ask AI page" title="Expand to the Ask AI page" onClick={() => navigate("/analyst")}>
            <Maximize2Icon />
          </Button>
          <Button variant="ghost" size="icon-sm" aria-label="Close the analyst" onClick={() => setOpen(false)}>
            <XIcon />
          </Button>
        </header>
        <div ref={setPanelHost} className="flex min-h-0 flex-1 flex-col" />
      </aside>
    </>
  );
}

/** One chat runtime for the whole app, its thread portalled into whichever host is showing: the Ask AI page, or the
 * side panel on tablets and desktops. Moving between hosts keeps the conversation; "New chat" remounts only this. */
export function ChatHost() {
  const { route } = useRouter();
  const { open, panelHost, pageHost } = useChat();
  const wide = useMediaQuery(MD);
  const target = route === "/analyst" ? pageHost : wide && open ? panelHost : null;
  return <ChatRuntime>{target ? createPortal(<Thread />, target) : null}</ChatRuntime>;
}
