import { LibraryBigIcon, SparklesIcon, SquarePenIcon, XIcon } from "lucide-react";
import { useEffect } from "react";

import { Capabilities } from "@/components/chat/Capabilities";
import { PromptGallery } from "@/components/chat/PromptGallery";
import { useChat } from "@/components/chat/runtime";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";

/** Prompts and capabilities in a sheet: from the bottom on phones, from the right on wider screens. */
function GallerySheet({ onClose, onPick }: { onClose: () => void; onPick: (text: string) => void }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50" role="dialog" aria-modal aria-label="Prompts and capabilities">
      <button type="button" aria-label="Close" tabIndex={-1} className="absolute inset-0 cursor-default bg-black/40" onClick={onClose} />
      <div className="bg-card animate-fade-in-up absolute inset-x-0 bottom-0 flex max-h-[88dvh] flex-col rounded-t-2xl border-t pb-[env(safe-area-inset-bottom)] shadow-pop md:inset-y-0 md:right-0 md:left-auto md:max-h-none md:w-[420px] md:rounded-none md:border-t-0 md:border-l">
        <div className="flex items-center gap-2 border-b px-4 py-3">
          <LibraryBigIcon className="text-brand size-4" />
          <h2 className="flex-1 text-[15px] font-semibold">Prompts</h2>
          <Button variant="ghost" size="icon-sm" aria-label="Close prompts" onClick={onClose}>
            <XIcon />
          </Button>
        </div>
        <div className="min-h-0 flex-1 space-y-6 overflow-y-auto px-4 py-4">
          <PromptGallery onPick={onPick} />
          <section className="space-y-3 border-t pt-4">
            <h3 className="text-[15px] font-semibold">What the analyst can do</h3>
            <Capabilities />
          </section>
        </div>
      </div>
    </div>
  );
}

/** The Floor Analyst as a full page: the conversation, the prompt gallery and what the agent can reach. The chat itself
 * is portalled in from the app-wide runtime (ChatHost), so it continues the side panel's conversation. */
export function AnalystPage() {
  const { setPageHost, newChat, running, ask, galleryOpen, setGalleryOpen } = useChat();
  return (
    <div className="mx-auto flex h-full w-full max-w-[1500px] gap-6 md:px-6 md:py-5">
      <section aria-label="Floor Analyst" className="bg-card md:shadow-card flex min-h-0 min-w-0 flex-1 flex-col md:rounded-xl md:border">
        <header className="flex shrink-0 items-center gap-2.5 border-b px-4 py-2.5">
          <span className="bg-primary text-primary-foreground grid size-9 shrink-0 place-items-center rounded-xl">
            <SparklesIcon className="size-[18px]" />
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-brand text-[10.5px] font-bold tracking-[0.12em] uppercase">Ask AI</p>
            <h1 className="truncate text-[16px] leading-tight font-semibold tracking-tight">
              Floor Analyst <span className="text-muted-foreground hidden font-normal sm:inline">· {running ? "answering…" : "AI agent on the project data"}</span>
            </h1>
          </div>
          <Button variant="outline" size="sm" className="@5xl/main:hidden" onClick={() => setGalleryOpen(true)}>
            <LibraryBigIcon /> Prompts
          </Button>
          <Button variant="ghost" size="sm" onClick={newChat} disabled={running} title="Start a new conversation" aria-label="New chat">
            <SquarePenIcon /> <span className="hidden sm:inline">New chat</span>
          </Button>
        </header>
        <div ref={setPageHost} className="flex min-h-0 flex-1 flex-col" />
      </section>
      <aside aria-label="Prompts and capabilities" className="hidden w-[380px] shrink-0 flex-col gap-5 overflow-y-auto pb-1 @5xl/main:flex">
        <Card>
          <CardHeader title="Prompts to try" description="Click one to ask it. The blue badge marks answers no dashboard page shows." />
          <CardBody>
            <PromptGallery onPick={ask} />
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="What the analyst can do" description="12 typed, read-only tools on the same database as the dashboard." />
          <CardBody>
            <Capabilities />
          </CardBody>
        </Card>
      </aside>
      {galleryOpen && <GallerySheet onClose={() => setGalleryOpen(false)} onPick={ask} />}
    </div>
  );
}
