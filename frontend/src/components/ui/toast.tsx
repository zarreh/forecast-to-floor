import { AlertTriangleIcon, InfoIcon, XIcon } from "lucide-react";
import { createContext, type ReactNode, useCallback, useContext, useState } from "react";

import { cn } from "@/lib/utils";

interface Toast {
  id: number;
  title: string;
  body?: string;
  tone: "error" | "info";
}

const ToastContext = createContext<(t: Omit<Toast, "id">) => void>(() => {});

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const dismiss = useCallback((id: number) => setToasts((ts) => ts.filter((t) => t.id !== id)), []);
  const push = useCallback(
    (t: Omit<Toast, "id">) => {
      const id = Date.now() + Math.random();
      setToasts((ts) => [...ts.slice(-2), { ...t, id }]);
      window.setTimeout(() => dismiss(id), 7000);
    },
    [dismiss],
  );
  return (
    <ToastContext.Provider value={push}>
      {children}
      <div aria-live="polite" className="pointer-events-none fixed bottom-20 left-1/2 md:bottom-4 z-[60] flex w-[min(24rem,92vw)] -translate-x-1/2 flex-col gap-2">
        {toasts.map((t) => (
          <div
            key={t.id}
            role={t.tone === "error" ? "alert" : "status"}
            className="bg-popover shadow-pop animate-fade-in-up pointer-events-auto flex items-start gap-2.5 rounded-lg border px-3.5 py-3 text-[13px]"
          >
            {t.tone === "error" ? (
              <AlertTriangleIcon className="text-danger mt-0.5 size-4 shrink-0" />
            ) : (
              <InfoIcon className="text-brand mt-0.5 size-4 shrink-0" />
            )}
            <div className="min-w-0 flex-1">
              <p className="font-medium">{t.title}</p>
              {t.body && <p className={cn("text-muted-foreground mt-0.5")}>{t.body}</p>}
            </div>
            <button type="button" aria-label="Dismiss" onClick={() => dismiss(t.id)} className="text-muted-foreground hover:text-foreground">
              <XIcon className="size-4" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export const useToast = () => useContext(ToastContext);
