import { useMemo } from "react";

import { api, type Breakdown, type HolidayRow, type Split } from "./api";
import { useApi } from "./useApi";

export const FORECAST_ORIGIN = "2024-03-15";
export const STUDY = "test_period";

export const useOverview = () => useApi("overview", api.overview);
export const useHealth = () => useApi("health", api.health);
export const useWarehouses = () => useApi("warehouses", api.warehouses);
export const useOrigins = () => useApi("origins", api.origins);

export const useLeaderboard = (split: Split, best: boolean) =>
  useApi(`leaderboard:${split}:${best}`, () => api.leaderboard({ split, best_per_model_type: best, limit: 500 }));

export const useForecast = (warehouse?: string) => useApi(`forecast:${warehouse ?? "*"}`, () => api.forecast(warehouse));

export const useExplanation = (warehouse: string, date: string | undefined) =>
  useApi(date ? `explain:${warehouse}:${date}` : null, () => api.explain(warehouse, date));

export const useActuals = (warehouse?: string, start?: string, end?: string) =>
  useApi(`actuals:${warehouse ?? "*"}:${start ?? ""}:${end ?? ""}`, () => api.actuals({ warehouse, start, end }));

/** Holiday dates for dated charts; empty until they arrive (or if the read fails), so a chart never waits on them. */
export function useHolidays(warehouse?: string, start?: string, end?: string, enabled = true): readonly HolidayRow[] {
  const q = useApi(enabled ? `holidays:${warehouse ?? "*"}:${start ?? ""}:${end ?? ""}` : null, () => api.holidays({ warehouse, start, end }));
  return q.data ?? NO_HOLIDAYS;
}
const NO_HOLIDAYS: readonly HolidayRow[] = [];

export const useCompare = (setups: readonly string[], breakdown: Breakdown, split: Split) =>
  useApi(setups.length ? `compare:${split}:${breakdown}:${setups.join(",")}` : null, () => api.compare(setups, breakdown, split));

export const useBacktest = (setups: readonly string[], origin: string | undefined, warehouse: string, split: Split) =>
  useApi(
    setups.length && origin ? `backtest:${split}:${origin}:${warehouse}:${setups.join(",")}` : null,
    () => api.backtestSeries({ setups, origin: origin ?? "", warehouse, split }),
  );

export const useFeatureImportance = (setup: string | undefined) =>
  useApi(setup ? `fi:${setup}` : null, () => api.featureImportance(setup ?? "", 20));

export const usePlans = () => useApi(`plans:${STUDY}`, () => api.plans(STUDY));
export const useEvaluations = () => useApi(`evals:${STUDY}:all`, () => api.evaluations(STUDY));
export const useRoster = (planId: string | undefined) => useApi(planId ? `roster:${planId}` : null, () => api.roster(planId ?? ""));
export const useDaily = (planId: string | undefined, warehouse: string) =>
  useApi(planId ? `daily:${planId}:${warehouse}` : null, () => api.daily(planId ?? "", warehouse));

/** setup label → model family, from the full leaderboards of both splits. */
export function useSetupFamilies(): ReadonlyMap<string, string> {
  const t = useLeaderboard("tuning", false);
  const c = useLeaderboard("confirm", false);
  return useMemo(() => {
    const m = new Map<string, string>();
    for (const r of [...(t.data ?? []), ...(c.data ?? [])]) m.set(r.setup, r.model_type);
    return m;
  }, [t.data, c.data]);
}
