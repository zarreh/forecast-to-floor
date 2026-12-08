import { BookOpenIcon, EllipsisIcon, MoonIcon, SunIcon, XIcon } from "lucide-react";
import { useEffect, useState } from "react";

import { useChat } from "@/components/chat/runtime";
import { Link, type Route, useRouter } from "@/lib/router";
import { useTheme } from "@/lib/theme";
import { cn } from "@/lib/utils";

import { GitHubIcon } from "./Header";
import { ASK_AI, NAV } from "./nav";
import { GITHUB_URL } from "./Sidebar";

const DOCS_URL = "https://docs-f2f.zarreh.ai/";
const TABS: Route[] = ["/", "/forecast"];
const TABS_AFTER: Route[] = ["/staffing"];
const IN_MORE: Route[] = ["/models", "/data"];
const MORE_HINT: Partial<Record<Route, string>> = { "/models": "Backtests and model comparison", "/data": "Warehouses and order history" };

const REVEAL_DELAY_MS = 150;
const isTyping = (t: EventTarget | null) => t instanceof HTMLElement && (t.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(t.tagName));

function Tab({ to }: { to: Route }) {
  const { route } = useRouter();
  const item = NAV.find((n) => n.to === to);
  if (!item) return null;
  const active = route === to;
  return (
    <Link
      to={to}
      aria-current={active ? "page" : undefined}
      className={cn("flex flex-col items-center justify-center gap-0.5 text-[10.5px] font-medium", active ? "text-brand" : "text-muted-foreground")}
    >
      <item.icon className="size-5" />
      {item.label}
    </Link>
  );
}

function MoreSheet({ onClose }: { onClose: () => void }) {
  const { theme, toggle } = useTheme();
  const { route } = useRouter();
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  const row = "flex h-12 w-full items-center gap-3 rounded-lg px-3 text-[15px] font-medium";
  return (
    <div className="fixed inset-0 z-50 md:hidden" role="dialog" aria-modal aria-label="More">
      <button type="button" aria-label="Close" tabIndex={-1} className="absolute inset-0 cursor-default bg-black/40" onClick={onClose} />
      <div className="bg-card animate-fade-in-up absolute inset-x-0 bottom-0 rounded-t-2xl border-t px-3 pt-2 pb-[calc(env(safe-area-inset-bottom)+0.75rem)] shadow-pop">
        <div className="flex items-center justify-between px-3 py-2">
          <h2 className="text-[15px] font-semibold">More</h2>
          <button type="button" aria-label="Close" onClick={onClose} className="text-muted-foreground grid size-10 place-items-center rounded-md">
            <XIcon className="size-5" />
          </button>
        </div>
        {NAV.filter((n) => IN_MORE.includes(n.to)).map((n) => (
          <Link key={n.to} to={n.to} onNavigate={onClose} aria-current={route === n.to ? "page" : undefined} className={cn(row, route === n.to ? "bg-accent text-brand" : "hover:bg-accent")}>
            <n.icon className="size-5" />
            <span className="flex-1">{n.label}</span>
            <span className="text-muted-foreground text-[12px] font-normal">{MORE_HINT[n.to]}</span>
          </Link>
        ))}
        <div className="my-2 border-t" />
        <button type="button" onClick={toggle} className={cn(row, "hover:bg-accent cursor-pointer")}>
          {theme === "dark" ? <SunIcon className="size-5" /> : <MoonIcon className="size-5" />}
          {theme === "dark" ? "Light theme" : "Dark theme"}
        </button>
        <a href={DOCS_URL} target="_blank" rel="noreferrer" className={cn(row, "hover:bg-accent")}>
          <BookOpenIcon className="size-5" /> Documentation
        </a>
        <a href={GITHUB_URL} target="_blank" rel="noreferrer" className={cn(row, "hover:bg-accent")}>
          <GitHubIcon className="size-5" /> Source on GitHub
        </a>
      </div>
    </div>
  );
}

/** Phones: the main pages as tabs, the analyst as the raised centre button, the rest under "More". Hidden while typing,
 * so the keyboard and the composer get the space. */
export function MobileTabBar() {
  const { route } = useRouter();
  const { running } = useChat();
  const [more, setMore] = useState(false);
  const [typing, setTyping] = useState(false);
  useEffect(() => {
    let reveal: number | undefined;
    // Tapping Send moves focus off the composer on mousedown; showing the bar at once would move Send before the click lands.
    const later = () => {
      window.clearTimeout(reveal);
      reveal = window.setTimeout(() => setTyping(false), REVEAL_DELAY_MS);
    };
    const onIn = (e: FocusEvent) => {
      if (!isTyping(e.target)) return later();
      window.clearTimeout(reveal);
      setTyping(true);
    };
    document.addEventListener("focusin", onIn);
    document.addEventListener("focusout", later);
    return () => {
      window.clearTimeout(reveal);
      document.removeEventListener("focusin", onIn);
      document.removeEventListener("focusout", later);
    };
  }, []);
  const askActive = route === ASK_AI.to;
  const moreActive = IN_MORE.includes(route);

  return (
    <>
      <nav aria-label="Pages" className={cn("bg-card relative z-20 shrink-0 border-t pb-[env(safe-area-inset-bottom)] md:hidden", typing && "hidden")}>
        <div className="grid h-14 grid-cols-5">
          {TABS.map((t) => (
            <Tab key={t} to={t} />
          ))}
          <Link to={ASK_AI.to} aria-current={askActive ? "page" : undefined} aria-label="Ask AI" className="flex flex-col items-center justify-end gap-0.5 pb-1.5 text-[10.5px] font-semibold">
            <span
              className={cn(
                "bg-primary text-primary-foreground -mt-6 grid size-12 place-items-center rounded-full border-4 shadow-pop",
                askActive ? "border-primary-soft" : "border-card",
              )}
            >
              <ASK_AI.icon className={cn("size-5", running && "animate-pulse")} />
            </span>
            <span className={askActive ? "text-brand" : "text-foreground"}>Ask AI</span>
          </Link>
          {TABS_AFTER.map((t) => (
            <Tab key={t} to={t} />
          ))}
          <button
            type="button"
            onClick={() => setMore(true)}
            aria-haspopup="dialog"
            className={cn("flex cursor-pointer flex-col items-center justify-center gap-0.5 text-[10.5px] font-medium", moreActive ? "text-brand" : "text-muted-foreground")}
          >
            <EllipsisIcon className="size-5" />
            More
          </button>
        </div>
      </nav>
      {more && <MoreSheet onClose={() => setMore(false)} />}
    </>
  );
}
