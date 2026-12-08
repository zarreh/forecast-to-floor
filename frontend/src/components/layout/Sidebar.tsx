import { ExternalLinkIcon, PanelLeftCloseIcon, PanelLeftOpenIcon } from "lucide-react";
import { useState } from "react";

import { Link, useRouter } from "@/lib/router";
import { cn } from "@/lib/utils";

import { ASK_AI, NAV } from "./nav";

export const GITHUB_URL = "https://github.com/zarreh/forecast-to-floor";
const COLLAPSED_KEY = "f2f-nav-collapsed";

/** Quiet list of pages: a subtle active tint and a primary-coloured bar. `compact` draws the icon rail. */
export function SidebarNav({ compact = false, onNavigate }: { compact?: boolean; onNavigate?: () => void }) {
  const { route } = useRouter();
  return (
    <nav aria-label="Pages" className="flex flex-col gap-0.5">
      {NAV.map((item) => {
        const active = route === item.to;
        return (
          <Link
            key={item.to}
            to={item.to}
            onNavigate={onNavigate}
            aria-current={active ? "page" : undefined}
            title={compact ? item.label : undefined}
            className={cn(
              "group relative flex h-9 items-center gap-2.5 rounded-md px-2.5 text-[13.5px] transition-colors",
              compact && "justify-center px-0",
              active ? "bg-accent text-foreground font-semibold" : "text-muted-foreground hover:bg-accent/60 hover:text-foreground font-medium",
            )}
          >
            {active && <span aria-hidden className="bg-primary absolute inset-y-1.5 -left-1.5 w-[3px] rounded-full" />}
            <item.icon className={cn("size-4 shrink-0", active && "text-brand")} />
            {!compact && <span className="truncate">{item.label}</span>}
          </Link>
        );
      })}
    </nav>
  );
}

/** The analyst's entry at the top of the sidebar: a tinted card when expanded, a tinted tile on the rail. */
function AskAiLink({ compact }: { compact: boolean }) {
  const { route } = useRouter();
  const active = route === ASK_AI.to;
  return (
    <Link
      to={ASK_AI.to}
      aria-current={active ? "page" : undefined}
      title={compact ? "Ask AI · Floor Analyst" : undefined}
      className={cn(
        "bg-primary-soft hover:border-primary/60 flex items-center rounded-xl border transition-colors",
        active ? "border-primary/70" : "border-primary/25",
        compact ? "mx-auto size-10 justify-center" : "gap-2.5 p-2",
      )}
    >
      <span className={cn("bg-primary text-primary-foreground grid shrink-0 place-items-center rounded-lg", compact ? "size-7" : "size-8")}>
        <ASK_AI.icon className="size-4" />
      </span>
      {!compact && (
        <span className="min-w-0">
          <span className="block text-[13.5px] leading-tight font-semibold">Ask AI</span>
          <span className="text-muted-foreground block truncate text-[11px]">Floor Analyst · 12 tools</span>
        </span>
      )}
    </Link>
  );
}

/** Pages on the left: an icon rail on tablets; on desktops a full list that the user can collapse to the rail. */
export function Sidebar() {
  const [collapsed, setCollapsedState] = useState(() => {
    try {
      return localStorage.getItem(COLLAPSED_KEY) === "1";
    } catch {
      return false;
    }
  });
  const setCollapsed = (v: boolean) => {
    setCollapsedState(v);
    try {
      localStorage.setItem(COLLAPSED_KEY, v ? "1" : "0");
    } catch {
      /* ignore */
    }
  };
  const full = !collapsed;
  const Toggle = collapsed ? PanelLeftOpenIcon : PanelLeftCloseIcon;

  return (
    <aside className={cn("bg-sidebar hidden shrink-0 flex-col border-r transition-[width] duration-150 md:flex md:w-16", full && "lg:w-60")}>
      <div className="flex-1 overflow-y-auto p-3">
        <div className={cn("hidden", full && "lg:block")}>
          <AskAiLink compact={false} />
          <p className="text-muted-foreground mt-5 mb-2 px-2.5 text-[11px] font-semibold tracking-[0.08em] uppercase">Dashboard</p>
          <SidebarNav />
        </div>
        <div className={cn("space-y-3", full && "lg:hidden")}>
          <AskAiLink compact />
          <SidebarNav compact />
        </div>
      </div>
      <div className={cn("hidden border-t px-4 pt-4", full && "lg:block")}>
        <p className="text-muted-foreground text-[11.5px] leading-relaxed">
          Kaggle Rohlik Orders Forecasting data. Staffing costs are synthetic assumptions.
        </p>
        <a
          href={GITHUB_URL}
          target="_blank"
          rel="noreferrer"
          className="text-muted-foreground hover:text-foreground mt-2 inline-flex items-center gap-1 text-[11.5px] font-medium"
        >
          Source on GitHub <ExternalLinkIcon className="size-3" />
        </a>
      </div>
      <div className={cn("hidden p-2 lg:flex", full ? "justify-end" : "justify-center")}>
        <button
          type="button"
          onClick={() => setCollapsed(!collapsed)}
          aria-label={collapsed ? "Expand the sidebar" : "Collapse the sidebar"}
          title={collapsed ? "Expand the sidebar" : "Collapse the sidebar"}
          className="text-muted-foreground hover:bg-accent hover:text-foreground grid size-8 cursor-pointer place-items-center rounded-md"
        >
          <Toggle className="size-4" />
        </button>
      </div>
    </aside>
  );
}
