import { BarsChart } from "@/components/charts/BarsChart";
import { eur } from "@/lib/format";
import { COST_COLOR, COST_COMPONENTS, COST_LABEL } from "@/lib/palette";

export interface CostRow {
  label: string;
  roster: number;
  overtime: number;
  temp: number;
  unmet: number;
}

/** Stacked cost components (roster / overtime / temps / unmet) per plan or scenario. */
export function CostBars({ rows, height = 220, horizontal = true }: { rows: readonly CostRow[]; height?: number; horizontal?: boolean }) {
  return (
    <BarsChart
      data={rows.map((r) => ({ ...r }))}
      category="label"
      layout={horizontal ? "horizontal-bars" : "vertical-bars"}
      stacked
      height={height}
      series={COST_COMPONENTS.map((c) => ({ key: c, label: COST_LABEL[c], color: COST_COLOR[c] }))}
      valueFormatter={(v) => eur(v)}
      axisFormatter={(v) => eur(v, { compact: true })}
      showLegend
      categoryWidth={175}
    />
  );
}
