import { DatabaseIcon, LineChartIcon } from "lucide-react";
import { useMemo } from "react";

import { TimeChart } from "@/components/charts/TimeChart";
import { AskButton } from "@/components/chat/AskButton";
import { promptText } from "@/components/chat/followUps";
import { useAnalystView } from "@/components/chat/runtime";
import { PageContainer } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { ChartSkeleton, TableSkeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/states";
import type { ActualRow } from "@/lib/api";
import { date, int, weekStart } from "@/lib/format";
import { seriesColor } from "@/lib/palette";
import { useActuals, useHolidays, useWarehouses } from "@/lib/queries";

const COUNTRY: Record<string, string> = { CZ: "Czechia", HU: "Hungary", DE: "Germany" };

/** Daily orders → average orders per open day, by week and warehouse (one row per week, a column per warehouse).
 * An average rather than a sum, so closed days (Sundays in Germany, holidays) don't show as dips; weeks with fewer
 * than 4 observed days are dropped. */
export function weeklyByWarehouse(rows: readonly ActualRow[]): { rows: Record<string, string | number>[]; warehouses: string[] } {
  const acc = new Map<string, Map<string, { sum: number; n: number }>>();
  const warehouses: string[] = [];
  for (const r of rows) {
    if (!warehouses.includes(r.warehouse)) warehouses.push(r.warehouse);
    const w = weekStart(r.date);
    const byWh = acc.get(w) ?? new Map<string, { sum: number; n: number }>();
    const cur = byWh.get(r.warehouse) ?? { sum: 0, n: 0 };
    cur.sum += r.orders;
    cur.n += 1;
    byWh.set(r.warehouse, cur);
    acc.set(w, byWh);
  }
  const out = [...acc.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([week, byWh]) => {
      const row: Record<string, string | number> = { date: week };
      for (const [wh, v] of byWh) if (v.n >= 4) row[wh] = Math.round(v.sum / v.n);
      return row;
    });
  return { rows: out, warehouses };
}

export function DataPage() {
  const wh = useWarehouses();
  const actuals = useActuals();
  const holidays = useHolidays();
  const weekly = useMemo(() => weeklyByWarehouse(actuals.data ?? []), [actuals.data]);
  const order = (wh.data ?? []).map((w) => w.warehouse);
  const series = (order.length ? order : weekly.warehouses).map((w, i) => ({ key: w, label: w, color: seriesColor(i) }));
  const extra = weekly.warehouses.filter((w) => !order.includes(w));
  useAnalystView("Data");

  return (
    <PageContainer>
      <Card>
        <CardHeader
          icon={<DatabaseIcon />}
          title="Warehouses"
          description="Rohlik Group e-grocery fulfilment centres in the Kaggle data. Average over the last 90 observed days."
          actions={<AskButton prompt={promptText("d_busiest") ?? ""} />}
        />
        <CardBody>
          {wh.error ? (
            <ErrorState error={wh.error} />
          ) : wh.loading ? (
            <TableSkeleton rows={7} />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-[13px]">
                <thead>
                  <tr className="text-muted-foreground border-b text-[12px]">
                    <th className="sticky-col px-3 py-2 text-left font-medium">Warehouse</th>
                    <th className="px-3 py-2 text-left font-medium">City</th>
                    <th className="px-3 py-2 text-left font-medium">Country</th>
                    <th className="hidden px-3 py-2 text-left font-medium @2xl/main:table-cell">History</th>
                    <th className="px-3 py-2 text-right font-medium">Days</th>
                    <th className="px-3 py-2 text-right font-medium">Avg orders / day</th>
                  </tr>
                </thead>
                <tbody>
                  {(wh.data ?? []).map((w, i) => (
                    <tr key={w.warehouse} className="hover:bg-muted/50 hover:[--row-bg:color-mix(in_srgb,var(--subtle)_60%,transparent)] border-b last:border-0">
                      <td className="sticky-col px-3 py-2 font-medium">
                        <span className="inline-flex items-center gap-2">
                          <span className="size-2 rounded-full" style={{ background: seriesColor(i) }} />
                          {w.warehouse}
                        </span>
                      </td>
                      <td className="px-3 py-2">{w.city}</td>
                      <td className="px-3 py-2">
                        <Badge title={COUNTRY[w.country]}>{w.country}</Badge>
                      </td>
                      <td className="text-muted-foreground hidden px-3 py-2 @2xl/main:table-cell">
                        {date(w.first_date)} – {date(w.last_date)}
                      </td>
                      <td className="px-3 py-2 text-right tabular-nums">{int(w.n_days)}</td>
                      <td className="px-3 py-2 text-right font-semibold tabular-nums">{int(w.avg_orders_last_90d)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardBody>
      </Card>

      <Card>
        <CardHeader
          icon={<LineChartIcon />}
          title="Weekly orders by warehouse"
          description="Average orders per open day, by week (Monday start). Munich opened in July 2021, Frankfurt in February 2022."
          actions={<AskButton prompt={promptText("d_weekday") ?? ""} />}
        />
        <CardBody>
          {actuals.error ? (
            <ErrorState error={actuals.error} />
          ) : actuals.loading ? (
            <ChartSkeleton height={380} />
          ) : (
            <TimeChart
              height={380}
              data={weekly.rows}
              series={[...series, ...extra.map((w, i) => ({ key: w, label: w, color: seriesColor(series.length + i) }))]}
              weekly
              holidays={holidays}
            />
          )}
        </CardBody>
      </Card>
    </PageContainer>
  );
}
