import { ExternalLinkIcon } from "lucide-react";

import { Link, useRouter } from "@/lib/router";
import { cn } from "@/lib/utils";

import { LogoMark } from "./Logo";
import { NAV } from "./nav";

export const GITHUB_URL = "https://github.com/zarreh/forecast-to-floor";

/** Full sidebar on large screens, an icon rail on tablets; the same list renders in the mobile drawer. */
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
              "group flex h-9 items-center gap-2.5 rounded-md px-2.5 text-[13.5px] font-medium transition-colors",
              compact && "justify-center px-0",
              active ? "bg-card text-foreground shadow-card border" : "text-muted-foreground hover:bg-muted hover:text-foreground border border-transparent",
            )}
          >
            <item.icon className={cn("size-4 shrink-0", active && "text-primary")} />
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
      <div className="flex h-14 items-center gap-2.5 border-b px-4 md:justify-center lg:justify-start">
        <LogoMark />
        <div className="hidden min-w-0 lg:block">
          <div className="truncate text-[14px] leading-tight font-semibold tracking-tight">Forecast-to-Floor</div>
          <div className="text-muted-foreground truncate text-[11px] leading-tight">Orders → staffing</div>
        </div>
      </div>
      <div className="flex-1 overflow-y-auto p-3">
        <div className="hidden lg:block">
          <p className="text-muted-foreground mb-2 px-2.5 text-[11px] font-semibold tracking-wider uppercase">Dashboard</p>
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
