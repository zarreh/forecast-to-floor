import { type AnchorHTMLAttributes, createContext, type MouseEvent, type ReactNode, useCallback, useContext, useEffect, useState } from "react";

/** A tiny pathname router: six static pages don't need a routing library. */
export const ROUTES = ["/", "/analyst", "/forecast", "/models", "/staffing", "/data"] as const;
export type Route = (typeof ROUTES)[number];

const normalize = (path: string): Route => {
  const p = path.replace(/\/+$/, "") || "/";
  return (ROUTES as readonly string[]).includes(p) ? (p as Route) : "/";
};

const RouterContext = createContext<{ route: Route; navigate: (to: Route) => void }>({
  route: "/",
  navigate: () => {},
});

export function RouterProvider({ children }: { children: ReactNode }) {
  const [route, setRoute] = useState<Route>(() => normalize(window.location.pathname));
  useEffect(() => {
    const onPop = () => setRoute(normalize(window.location.pathname));
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);
  const navigate = useCallback((to: Route) => {
    if (to !== window.location.pathname) window.history.pushState(null, "", to);
    setRoute(to);
    document.getElementById("main")?.scrollTo({ top: 0 });
  }, []);
  return <RouterContext.Provider value={{ route, navigate }}>{children}</RouterContext.Provider>;
}

export const useRouter = () => useContext(RouterContext);

export function Link({
  to,
  className,
  children,
  onNavigate,
  ...rest
}: { to: Route; className?: string; children: ReactNode; onNavigate?: () => void } & Omit<
  AnchorHTMLAttributes<HTMLAnchorElement>,
  "href" | "onClick"
>) {
  const { navigate } = useRouter();
  const onClick = (e: MouseEvent<HTMLAnchorElement>) => {
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
    e.preventDefault();
    navigate(to);
    onNavigate?.();
  };
  return (
    <a href={to} onClick={onClick} className={className} {...rest}>
      {children}
    </a>
  );
}
