import { MenuIcon, MoonIcon, SparklesIcon, SunIcon, XIcon } from "lucide-react";
import { useEffect, useState } from "react";

import { useChat } from "@/components/chat/runtime";
import { Button } from "@/components/ui/button";
import { useRouter } from "@/lib/router";
import { useTheme } from "@/lib/theme";
import { cn } from "@/lib/utils";

import { LogoMark } from "./Logo";
import { NAV } from "./nav";
import { GITHUB_URL, SidebarNav } from "./Sidebar";

function GitHubIcon({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden className={className} fill="currentColor">
      <path d="M12 .5a11.5 11.5 0 0 0-3.64 22.41c.58.1.79-.25.79-.56v-2c-3.2.7-3.88-1.37-3.88-1.37-.52-1.33-1.28-1.69-1.28-1.69-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.7 1.26 3.36.96.1-.75.4-1.26.73-1.55-2.55-.29-5.24-1.28-5.24-5.68 0-1.26.45-2.28 1.19-3.09-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.17 1.18a11 11 0 0 1 5.77 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.81 1.19 1.83 1.19 3.09 0 4.41-2.69 5.38-5.25 5.67.41.36.78 1.06.78 2.14v3.17c0 .31.21.67.8.56A11.5 11.5 0 0 0 12 .5Z" />
    </svg>
  );
}

export function TopBar() {
  const { route } = useRouter();
  const { theme, toggle } = useTheme();
  const { open, setOpen, running } = useChat();
  const [menu, setMenu] = useState(false);
  const page = NAV.find((n) => n.to === route) ?? NAV[0];

  useEffect(() => {
    if (!menu) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setMenu(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menu]);

  return (
    <header className="bg-background/80 sticky top-0 z-20 flex h-14 shrink-0 items-center gap-3 border-b px-4 backdrop-blur-md md:px-6">
      <Button variant="ghost" size="icon-sm" className="md:hidden" aria-label="Open navigation" onClick={() => setMenu(true)}>
        <MenuIcon />
      </Button>
      <div className="min-w-0 flex-1">
        <h1 className="truncate text-[15px] leading-tight font-semibold tracking-tight">{page?.title}</h1>
        <p className="text-muted-foreground hidden truncate text-[12px] leading-tight sm:block">{page?.description}</p>
      </div>
      <div className="flex items-center gap-1">
        <Button variant="ghost" size="icon-sm" aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`} onClick={toggle}>
          {theme === "dark" ? <SunIcon /> : <MoonIcon />}
        </Button>
        <a
          href={GITHUB_URL}
          target="_blank"
          rel="noreferrer"
          aria-label="GitHub repository"
          className="text-muted-foreground hover:bg-muted hover:text-foreground grid size-8 place-items-center rounded-md"
        >
          <GitHubIcon className="size-4" />
        </a>
        <Button
          variant={open ? "subtle" : "default"}
          size="sm"
          className="ms-1"
          aria-pressed={open}
          onClick={() => setOpen(!open)}
        >
          <SparklesIcon className={cn(running && "animate-pulse")} />
          <span className="hidden sm:inline">{open ? "Hide analyst" : "Ask the analyst"}</span>
        </Button>
      </div>

      {menu && (
        <div className="fixed inset-0 z-50 md:hidden" role="dialog" aria-modal aria-label="Navigation">
          <button type="button" aria-label="Close navigation" className="absolute inset-0 bg-black/40" onClick={() => setMenu(false)} />
          <div className="bg-sidebar animate-fade-in-up absolute inset-y-0 left-0 flex w-72 flex-col border-r p-3">
            <div className="mb-3 flex items-center gap-2.5 px-1">
              <LogoMark />
              <span className="flex-1 text-[14px] font-semibold">Forecast-to-Floor</span>
              <Button variant="ghost" size="icon-sm" aria-label="Close navigation" onClick={() => setMenu(false)}>
                <XIcon />
              </Button>
            </div>
            <SidebarNav onNavigate={() => setMenu(false)} />
          </div>
        </div>
      )}
    </header>
  );
}
