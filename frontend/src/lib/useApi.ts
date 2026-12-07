import { useEffect, useState } from "react";

/** Responses cached by key for the session, so revisiting a page renders instantly. */
const cache = new Map<string, unknown>();
const inflight = new Map<string, Promise<unknown>>();

export interface Query<T> {
  data: T | undefined;
  error: unknown;
  loading: boolean;
}

function load<T>(key: string, fetcher: () => Promise<T>): Promise<T> {
  const running = inflight.get(key);
  if (running) return running as Promise<T>;
  const p = fetcher().then(
    (v) => {
      cache.set(key, v);
      inflight.delete(key);
      return v;
    },
    (e: unknown) => {
      inflight.delete(key);
      throw e;
    },
  );
  inflight.set(key, p);
  return p;
}

/** Fetch with a cache key; pass `null` as key to skip. */
export function useApi<T>(key: string | null, fetcher: () => Promise<T>): Query<T> {
  const [state, setState] = useState<{ key: string | null; data: T | undefined; error: unknown }>(() => ({
    key,
    data: key ? (cache.get(key) as T | undefined) : undefined,
    error: undefined,
  }));

  // Reset synchronously when the key changes (render-time state adjustment, no effect round-trip).
  let current = state;
  if (state.key !== key) {
    current = { key, data: key ? (cache.get(key) as T | undefined) : undefined, error: undefined };
    setState(current);
  }

  useEffect(() => {
    if (!key || cache.has(key)) return;
    let alive = true;
    load(key, fetcher).then(
      (data) => alive && setState({ key, data, error: undefined }),
      (error: unknown) => alive && setState({ key, data: undefined, error }),
    );
    return () => {
      alive = false;
    };
    // The key identifies the request; the fetcher closure is recreated every render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);

  return { data: current.data, error: current.error, loading: !!key && current.data === undefined && !current.error };
}

export function invalidate(prefix: string): void {
  for (const k of cache.keys()) if (k.startsWith(prefix)) cache.delete(k);
}
