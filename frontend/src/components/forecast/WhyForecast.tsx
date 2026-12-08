import { ScanSearchIcon } from "lucide-react";

import { WaterfallQuery } from "@/components/charts/QueryChart";
import { AskButton } from "@/components/chat/AskButton";
import { explainPrompt } from "@/components/chat/askPrompts";
import type { ChartSpec } from "@/components/chat/queryChart";
import { useAnalystView } from "@/components/chat/runtime";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { Select } from "@/components/ui/controls";
import { ChartSkeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/states";
import { ApiError, type ForecastRow } from "@/lib/api";
import { featureName } from "@/lib/features";
import { date as fmtDate, int, pct, weekday } from "@/lib/format";
import { useExplanation } from "@/lib/queries";
import { cn } from "@/lib/utils";

const WATERFALL: ChartSpec = { type: "waterfall", x: "step", y: ["orders"] };
const DOCS_SHAP_URL = "https://docs-f2f.zarreh.ai/forecast/explainability/#why-this-forecast-shap";

const signed = (v: number) => `${v > 0 ? "+" : v < 0 ? "−" : ""}${int(Math.abs(v))}`;
const dayLabel = (d: ForecastRow) => `${weekday(d.date)} ${fmtDate(d.date, "short")}${d.holiday_name ? ` · ${d.holiday_name}` : ""}`;

/** The SHAP split of one forecast day: a waterfall from the recent level to the forecast, and the largest single
 * features. The day comes from the forecast chart (click) or the picker; it goes to the analyst as page context. */
export function WhyForecast({
  warehouse,
  days,
  day,
  onDay,
}: {
  warehouse: string;
  days: readonly ForecastRow[];
  day: string | undefined;
  onDay: (day: string) => void;
}) {
  const q = useExplanation(warehouse, day);
  useAnalystView("Forecast", day ? { date: day } : undefined, "explained day");
  const missing = q.error instanceof ApiError && q.error.status === 404;
  const x = q.data;

  return (
    <Card>
      <CardHeader
        icon={<ScanSearchIcon />}
        title="Why this forecast?"
        description="What the model attributes a day's forecast to, from the recent level to the forecast, in orders (SHAP). Click or tap a forecast day on the chart above, or pick one."
        actions={day ? <AskButton prompt={explainPrompt(warehouse, day)} /> : undefined}
      />
      <CardBody className="space-y-4">
        {days.length > 0 && day && (
          <Select label="Day" value={day} onChange={onDay} options={days.map((d) => ({ value: d.date, label: dayLabel(d) }))} />
        )}
        {!day ? (
          <EmptyState icon={ScanSearchIcon} title="No forecast to explain yet" />
        ) : missing ? (
          <EmptyState icon={ScanSearchIcon} title="This forecast hasn't been explained yet">
            Run <code className="font-mono">f2f forecast explain</code> to store its SHAP split.
          </EmptyState>
        ) : q.error ? (
          <ErrorState error={q.error} />
        ) : !x ? (
          <ChartSkeleton height={320} />
        ) : (
          <>
            <div className="grid gap-5 @3xl/main:grid-cols-[minmax(0,1fr)_minmax(220px,300px)]">
              <div className="min-w-0 space-y-2">
                <p className="text-[13.5px] font-semibold">{x.title}</p>
                <WaterfallQuery chart={WATERFALL} rows={x.steps} />
              </div>
              <div className="min-w-0">
                <p className="text-muted-foreground mb-2 text-[11px] font-semibold tracking-[0.05em] uppercase">Largest single features</p>
                <ul className="divide-y rounded-lg border">
                  {x.drivers.map((d) => (
                    <li key={d.feature} className="flex items-baseline gap-3 px-3 py-2 text-[12.5px]">
                      <span className="min-w-0 flex-1">
                        <span className="font-medium">{featureName(d.feature)}</span>
                        {d.value && <span className="text-muted-foreground"> = {d.value}</span>}
                        <span className="text-muted-foreground block text-[11px]">{d.family}</span>
                      </span>
                      <span className={cn("shrink-0 font-semibold tabular-nums", d.orders >= 0 ? "text-[var(--chart-1)]" : "text-[var(--chart-8)]")}>
                        {signed(d.orders)}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
            <p className="text-muted-foreground text-[12px] leading-relaxed">
              The tree models ({pct(x.tree_share, 0)} of the ensemble) are explained exactly; the <b className="font-medium">{x.blend} blend</b> is
              what the {x.blend} models add on top, which SHAP doesn't explain. These are the model's attributions, not causes.{" "}
              <a href={DOCS_SHAP_URL} target="_blank" rel="noreferrer" className="text-brand font-medium hover:underline">
                How it's computed
              </a>
            </p>
          </>
        )}
      </CardBody>
    </Card>
  );
}
