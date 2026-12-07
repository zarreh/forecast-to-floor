import { ReferenceLine } from "recharts";

import { type Holiday, holidayNames, MANY_HOLIDAYS, withHolidayNames } from "@/lib/holidays";

/**
 * A dashed amber line at each point holding a holiday, with no text on the chart. The names go in the tooltip label
 * instead (`labelFormatter`), as in ironfe: a long series leaves no room to print them.
 */
export function holidayMarkers(holidays: readonly Holiday[] | undefined, xs: readonly string[], spanDays = 1) {
  const names = holidayNames(holidays ?? [], xs, spanDays);
  return {
    lines: [...names.keys()].map((x) => (
      <ReferenceLine key={`holiday-${x}`} x={x} stroke="var(--chart-3)" strokeOpacity={names.size > MANY_HOLIDAYS ? 0.3 : 0.7} strokeDasharray="3 3" />
    )),
    count: names.size,
    labelFormatter: (day: string, x: unknown) => withHolidayNames(day, names.get(String(x))),
  };
}
