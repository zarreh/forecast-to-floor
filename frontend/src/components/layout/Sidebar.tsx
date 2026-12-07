import { ExternalLinkIcon } from "lucide-react";

import { Link, useRouter } from "@/lib/router";
import { cn } from "@/lib/utils";

import { NAV } from "./nav";

export const GITHUB_URL = "https://github.com/zarreh/forecast-to-floor";

/** Quiet list of pages: a subtle active tint and a primary-coloured bar. Icon rail on tablets; the same list fills the mobile drawer. */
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

export function Sidebar() {
  return (
    <aside className="bg-sidebar hidden shrink-0 flex-col border-r md:flex md:w-16 lg:w-60">
      <div className="flex-1 overflow-y-auto p-3">
        <div className="hidden lg:block">
          <p className="text-muted-foreground mb-2 px-2.5 text-[11px] font-semibold tracking-[0.08em] uppercase">Dashboard</p>
          <SidebarNav />
        </div>
        <div className="lg:hidden">
          <SidebarNav compact />
        </div>
      </div>
      <div className="hidden border-t p-4 lg:block">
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
    </aside>
  );
}
