import { CalendarClockIcon, InfoIcon, TrendingUpIcon } from "lucide-react";
import { useMemo, useState } from "react";

import { TimeChart, type TimeRow } from "@/components/charts/TimeChart";
import { AskButton } from "@/components/chat/AskButton";
import { forecastPrompt } from "@/components/chat/askPrompts";
import { promptText } from "@/components/chat/followUps";
import { useAnalystView } from "@/components/chat/runtime";
import { WhyForecast } from "@/components/forecast/WhyForecast";
import { PageContainer } from "@/components/page";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Segmented } from "@/components/ui/controls";
import { Kpi } from "@/components/ui/kpi";
import { ChartSkeleton, TableSkeleton } from "@/components/ui/skeleton";
import { Callout, EmptyState, ErrorState } from "@/components/ui/states";
import type { ForecastRow } from "@/lib/api";
import { holidaysFromRows } from "@/lib/holidays";
import { addDays, date, int, pct, splitSetup } from "@/lib/format";
import { FORECAST_ORIGIN, useActuals, useForecast, useOverview, useWarehouses } from "@/lib/queries";
import { cn } from "@/lib/utils";

const HISTORY_DAYS = 120;

interface Totals {
  warehouse: string;
  days: number;
  yhat: number;
  p10: number;
  p90: number;
}

export function totalsByWarehouse(rows: readonly ForecastRow[]): Totals[] {
  const m = new Map<string, Totals>();
  for (const r of rows) {
    const t = m.get(r.warehouse) ?? { warehouse: r.warehouse, days: 0, yhat: 0, p10: 0, p90: 0 };
    t.days += 1;
    t.yhat += r.yhat;
    t.p10 += r.p10;
    t.p90 += r.p90;
    m.set(r.warehouse, t);
  }
  return [...m.values()].sort((a, b) => b.yhat - a.yhat);
}

function TotalsTable({ rows, selected, onSelect }: { rows: Totals[]; selected: string; onSelect: (w: string) => void }) {
  const all = rows.reduce(
    (a, r) => ({ ...a, days: Math.max(a.days, r.days), yhat: a.yhat + r.yhat, p10: a.p10 + r.p10, p90: a.p90 + r.p90 }),
    { warehouse: "All warehouses", days: 0, yhat: 0, p10: 0, p90: 0 },
  );
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-[13px]">
        <thead>
          <tr className="text-muted-foreground border-b text-[12px]">
            <th className="sticky-col px-3 py-2 text-left font-medium">Warehouse</th>
            <th className="px-3 py-2 text-right font-medium">Forecast total</th>
            <th className="px-3 py-2 text-right font-medium">P10 total</th>
            <th className="px-3 py-2 text-right font-medium">P90 total</th>
            <th className="px-3 py-2 text-right font-medium">Avg / day</th>
            <th className="hidden px-3 py-2 text-right font-medium @xl/main:table-cell">Days</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr
              key={r.warehouse}
              onClick={() => onSelect(r.warehouse)}
              className={cn("hover:bg-muted/60 hover:[--row-bg:color-mix(in_srgb,var(--subtle)_60%,transparent)] cursor-pointer border-b", selected === r.warehouse && "bg-primary-soft/50 [--row-bg:color-mix(in_srgb,var(--color-primary-soft)_50%,transparent)]")}
            >
              <td className="sticky-col px-3 py-2 font-medium">{r.warehouse}</td>
              <td className="px-3 py-2 text-right tabular-nums">{int(r.yhat)}</td>
              <td className="text-muted-foreground px-3 py-2 text-right tabular-nums">{int(r.p10)}</td>
              <td className="text-muted-foreground px-3 py-2 text-right tabular-nums">{int(r.p90)}</td>
              <td className="px-3 py-2 text-right tabular-nums">{int(r.yhat / r.days)}</td>
              <td className="text-muted-foreground hidden px-3 py-2 text-right tabular-nums @xl/main:table-cell">{r.days}</td>
            </tr>
          ))}
          <tr className="bg-subtle font-semibold [--row-bg:var(--subtle)]">
            <td className="sticky-col px-3 py-2">{all.warehouse}</td>
            <td className="px-3 py-2 text-right tabular-nums">{int(all.yhat)}</td>
            <td className="px-3 py-2 text-right tabular-nums">{int(all.p10)}</td>
            <td className="px-3 py-2 text-right tabular-nums">{int(all.p90)}</td>
            <td className="px-3 py-2 text-right tabular-nums">{all.days ? int(all.yhat / all.days) : "–"}</td>
            <td className="hidden px-3 py-2 text-right tabular-nums @xl/main:table-cell">{all.days}</td>
          </tr>
        </tbody>
      </table>
    </div>
  );
}

export function ForecastPage() {
  const wh = useWarehouses();
  const overview = useOverview();
  const [picked, setPicked] = useState<string | null>(null);
  const [dayPick, setDayPick] = useState<{ warehouse: string; date: string } | null>(null);
  const warehouse = picked ?? wh.data?.[0]?.warehouse ?? "Prague_1";
  const start = addDays(FORECAST_ORIGIN, -(HISTORY_DAYS - 1));
  const actuals = useActuals(warehouse, start, FORECAST_ORIGIN);
  const forecast = useForecast(warehouse);
  const allForecast = useForecast();
  const run = overview.data?.final_run;
  useAnalystView("Forecast", { warehouse });

  const rows = useMemo<TimeRow[]>(() => {
    const out: TimeRow[] = (actuals.data ?? []).map((a) => ({
      date: a.date,
      orders: a.orders,
    }));
    const fc = forecast.data ?? [];
    // Join the forecast to the last observed day so the two lines meet at the origin.
    const last = out[out.length - 1];
    if (last && fc.length) {
      last.yhat = last.orders;
    }
    for (const f of fc) out.push({ date: f.date, yhat: f.yhat, p10: f.p10, p90: f.p90, });
    return out;
  }, [actuals.data, forecast.data]);

  const totals = useMemo(() => totalsByWarehouse(allForecast.data ?? []), [allForecast.data]);
  const mine = totals.find((t) => t.warehouse === warehouse);
  const recentAvg = useMemo(() => {
    const a = (actuals.data ?? []).slice(-28);
    return a.length ? a.reduce((s, r) => s + r.orders, 0) / a.length : undefined;
  }, [actuals.data]);
  const hasForecast = (forecast.data?.length ?? 0) > 0;
  const forecastDays = useMemo(() => forecast.data ?? [], [forecast.data]);
  // The explained day: the one picked for this warehouse, else its first holiday, else its peak day.
  const day = useMemo(() => {
    if (dayPick?.warehouse === warehouse && forecastDays.some((f) => f.date === dayPick.date)) return dayPick.date;
    return (forecastDays.find((f) => f.holiday_name) ?? [...forecastDays].sort((a, b) => b.yhat - a.yhat)[0])?.date;
  }, [dayPick, warehouse, forecastDays]);
  const pickDay = (d: string) => {
    if (forecastDays.some((f) => f.date === d)) setDayPick({ warehouse, date: d });
  };
  const holidays = (forecast.data ?? []).filter((f) => f.holiday_name);
  const calendar = useMemo(() => [...holidaysFromRows(actuals.data ?? []), ...holidaysFromRows(forecast.data ?? [])], [actuals.data, forecast.data]);

  return (
    <PageContainer>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Segmented
          label="Warehouse"
          value={warehouse}
          onChange={setPicked}
          options={(wh.data ?? []).map((w) => ({ value: w.warehouse, label: w.warehouse.replace("_", " ") }))}
        />
        {run && (
          <p className="text-muted-foreground text-[12.5px]">
            Model <span className="text-foreground font-mono text-[12px]">{splitSetup(run.setup).name}</span> · origin{" "}
            {date(run.cutoff)}
          </p>
        )}
      </div>

      <div className="grid grid-cols-2 gap-3 @3xl/main:grid-cols-4">
        <Kpi label={`Forecast orders · ${mine?.days ?? 61} days`} value={int(mine?.yhat)} pending={!mine ? "Final forecast pending" : undefined} loading={allForecast.loading} />
        <Kpi
          label="Forecast avg / day"
          value={int(mine ? mine.yhat / mine.days : undefined)}
          pending={!mine ? true : undefined}
          loading={allForecast.loading}
          sub={recentAvg ? `Last 28 days: ${int(recentAvg)}` : undefined}
          delta={mine && recentAvg ? `${mine.yhat / mine.days >= recentAvg ? "+" : "−"}${pct(Math.abs(mine.yhat / mine.days / recentAvg - 1), 1)}` : undefined}
        />
        <Kpi
          label="80% interval (total)"
          value={mine ? `${int(mine.p10)} – ${int(mine.p90)}` : undefined}
          pending={!mine ? true : undefined}
          loading={allForecast.loading}
          className="[&_span.text-2xl]:text-lg"
        />
        <Kpi label="Holidays in the period" value={int(holidays.length)} pending={!hasForecast ? true : undefined} loading={forecast.loading} sub={holidays.slice(0, 2).map((h) => h.holiday_name).join(", ") || undefined} />
      </div>

      <Card>
        <CardHeader
          icon={<TrendingUpIcon />}
          title={`Daily orders · ${warehouse.replace("_", " ")}`}
          description={`Last ${HISTORY_DAYS} days of actuals, then the test-period forecast with its P10–P90 band. Click or tap a forecast day to see why it is what it is.`}
          actions={<AskButton prompt={forecastPrompt(warehouse)} />}
        />
        <CardBody className="space-y-3">
          {actuals.error ? (
            <ErrorState error={actuals.error} />
          ) : actuals.loading || forecast.loading ? (
            <ChartSkeleton height={340} />
          ) : (
            <>
              {!hasForecast && (
                <Callout icon={InfoIcon} tone="warning">
                  The final test-period forecast hasn't been produced yet. Actuals are shown; the forecast line and band
                  appear here as soon as it lands in the database.
                </Callout>
              )}
              <TimeChart
                height={340}
                data={rows}
                series={[
                  { key: "orders", label: "Actual orders", color: "var(--chart-actual)", width: 1.5 },
                  ...(hasForecast ? [{ key: "yhat", label: "Forecast", color: "var(--chart-forecast)", width: 2 }] : []),
                ]}
                band={hasForecast ? { lo: "p10", hi: "p90", label: "P10–P90" } : undefined}
                marker={{ x: FORECAST_ORIGIN, label: "Forecast origin" }}
                holidays={calendar}
                selected={hasForecast ? day : undefined}
                selectedLabel="Explained"
                onSelect={hasForecast ? pickDay : undefined}
              />
            </>
          )}
        </CardBody>
      </Card>

      {hasForecast && <WhyForecast warehouse={warehouse} days={forecastDays} day={day} onDay={pickDay} />}

      <Card>
        <CardHeader
          icon={<CalendarClockIcon />}
          title="Test-period totals by warehouse"
          description="Sums of daily values, Mar 16 – May 15, 2024. Click a row to chart it."
          actions={<AskButton prompt={promptText("f_highest") ?? ""} />}
        />
        <CardBody>
          {allForecast.error ? (
            <ErrorState error={allForecast.error} />
          ) : allForecast.loading ? (
            <TableSkeleton rows={7} />
          ) : totals.length === 0 ? (
            <EmptyState icon={CalendarClockIcon} title="No final forecast yet">
              The selected model's test-period forecast is still being produced. Backtest results are already in the
              Model Lab.
            </EmptyState>
          ) : (
            <TotalsTable rows={totals} selected={warehouse} onSelect={setPicked} />
          )}
        </CardBody>
      </Card>
    </PageContainer>
  );
}
