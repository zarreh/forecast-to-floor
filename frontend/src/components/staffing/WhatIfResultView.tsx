import { ArrowRightIcon } from "lucide-react";

import { Kpi } from "@/components/ui/kpi";
import type { WhatIfResult } from "@/lib/api";
import { date, eur, humanize, int, signedEur, signedInt, signedPct } from "@/lib/format";
import { cn } from "@/lib/utils";

import { CostBars } from "./CostBars";

function tone(delta: number): "good" | "bad" | "neutral" {
  return delta < 0 ? "good" : delta > 0 ? "bad" : "neutral";
}

/** Baseline vs scenario: cost, headcount, cost per order and the cost components side by side. */
export function WhatIfResultView({ result, compact = false }: { result: WhatIfResult; compact?: boolean }) {
  const { baseline: b, scenario: s, delta: d } = result;
  const grid = compact ? "grid-cols-2" : "grid-cols-2 @5xl/main:grid-cols-4";
  return (
    <div className="space-y-4">
      <div className={`grid gap-3 ${grid}`}>
        <Kpi
          label="Total cost"
          value={eur(s.costs_eur.total, { compact: true })}
          sub={`Baseline ${eur(b.costs_eur.total, { compact: true })}`}
          delta={signedPct(d.total_cost_pct)}
          deltaTone={tone(d.total_cost_eur)}
        />
        <Kpi
          label="Cost change"
          value={signedEur(d.total_cost_eur, { compact: true })}
          sub={`${date(result.period[0], "short")} – ${date(result.period[1])}`}
        />
        <Kpi
          label="Headcount"
          value={int(s.headcount)}
          sub={`Baseline ${int(b.headcount)}`}
          delta={signedInt(d.headcount)}
          deltaTone="neutral"
        />
        <Kpi
          label="Cost per order"
          value={eur(d.cost_per_order_scenario, { cents: true })}
          sub={
            <span className="inline-flex items-center gap-1">
              {eur(d.cost_per_order_baseline, { cents: true })} <ArrowRightIcon className="size-3" />{" "}
              {eur(d.cost_per_order_scenario, { cents: true })}
            </span>
          }
          deltaTone={tone(d.cost_per_order_scenario - d.cost_per_order_baseline)}
          delta={signedPct(d.cost_per_order_baseline ? d.cost_per_order_scenario / d.cost_per_order_baseline - 1 : null)}
        />
      </div>
      <CostBars
        height={compact ? 150 : 170}
        rows={[
          { label: "Baseline", ...b.costs_eur },
          { label: "Scenario", ...s.costs_eur },
        ]}
      />
      {!compact && <Details result={result} />}
      {(!/optimal/i.test(b.status) || !/optimal/i.test(s.status)) && (
        <p className="text-muted-foreground text-[12px]">
          Solver status: baseline {b.status}, scenario {s.status}.
        </p>
      )}
    </div>
  );
}

function Details({ result }: { result: WhatIfResult }) {
  const { baseline: b, scenario: s } = result;
  const shifts = [...new Set([...Object.keys(b.headcount_by_shift), ...Object.keys(s.headcount_by_shift)])];
  const rows: { label: string; b: number; s: number; unit: string; lowerIsBetter?: boolean }[] = [
    { label: "Required hours", b: b.hours.required, s: s.hours.required, unit: "h" },
    { label: "Rostered hours", b: b.hours.rostered, s: s.hours.rostered, unit: "h" },
    { label: "Overtime hours", b: b.hours.overtime, s: s.hours.overtime, unit: "h", lowerIsBetter: true },
    { label: "Temp hours", b: b.hours.temp, s: s.hours.temp, unit: "h", lowerIsBetter: true },
    { label: "Unmet hours", b: b.hours.unmet, s: s.hours.unmet, unit: "h", lowerIsBetter: true },
    { label: "Idle rostered hours", b: b.idle_hours, s: s.idle_hours, unit: "h", lowerIsBetter: true },
    ...shifts.map((sh) => ({
      label: `Workers · ${humanize(sh)} shift`,
      b: b.headcount_by_shift[sh] ?? 0,
      s: s.headcount_by_shift[sh] ?? 0,
      unit: "",
    })),
  ];
  return (
    <div className="overflow-x-auto rounded-lg border">
      <table className="w-full text-[12.5px]">
        <thead className="bg-subtle text-muted-foreground">
          <tr className="border-b">
            <th className="px-3 py-1.5 text-left font-medium">Plan detail</th>
            <th className="px-3 py-1.5 text-right font-medium">Baseline</th>
            <th className="px-3 py-1.5 text-right font-medium">Scenario</th>
            <th className="px-3 py-1.5 text-right font-medium">Change</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const d = r.s - r.b;
            return (
              <tr key={r.label} className="border-b last:border-0">
                <td className="px-3 py-1.5">{r.label}</td>
                <td className="text-muted-foreground px-3 py-1.5 text-right tabular-nums">{int(r.b)}</td>
                <td className="px-3 py-1.5 text-right font-medium tabular-nums">{int(r.s)}</td>
                <td
                  className={cn(
                    "px-3 py-1.5 text-right tabular-nums",
                    r.lowerIsBetter && d > 0 && "text-danger",
                    r.lowerIsBetter && d < 0 && "text-success",
                    (!r.lowerIsBetter || d === 0) && "text-muted-foreground",
                  )}
                >
                  {signedInt(d)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
