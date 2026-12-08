import { describe, expect, it } from "vitest";

import {
  average,
  categoryText,
  chartSpec,
  facets,
  formatterFor,
  grid,
  heat,
  highlighted,
  horizontalBars,
  landmarks,
  plotted,
  rightAxis,
  scatterGroups,
  tableMode,
  waterfall,
} from "./queryChart";

const WH = ["Prague_1", "Brno_1", "Munich_1"];

describe("chart specs from payloads", () => {
  const rows = [{ warehouse: "Prague_1", orders: 1 }];
  it("accepts a spec whose columns are in the rows", () => {
    expect(chartSpec({ type: "bar", x: "warehouse", y: ["orders"] }, rows)).toEqual({ type: "bar", x: "warehouse", y: ["orders"] });
    expect(chartSpec({ type: "tiles" }, rows)).toEqual({ type: "tiles" });
  });
  it("rejects unknown types, missing columns and empty rows", () => {
    expect(chartSpec({ type: "pie", x: "warehouse", y: ["orders"] }, rows)).toBeNull();
    expect(chartSpec({ type: "bar", x: "wh", y: ["orders"] }, rows)).toBeNull();
    expect(chartSpec({ type: "line", x: "warehouse", y: ["orders"], series: "kind" }, rows)).toBeNull();
    expect(chartSpec({ type: "bar", x: "warehouse", y: ["orders"] }, [])).toBeNull();
    expect(chartSpec(null, rows)).toBeNull();
  });
});

describe("units by column", () => {
  it("shows shares stored as fractions, or already in percent, as percentages", () => {
    expect(formatterFor("wmape_mean").full(0.0488)).toBe("4.88%");
    expect(formatterFor("wmape_mean").short(0.0488)).toBe("4.9%");
    expect(formatterFor("wmape_pct", [{ wmape_pct: 4.88 }]).full(4.88)).toBe("4.88%");
    expect(formatterFor("bias_mean").full(0.0123)).toBe("+1.23%");
  });
  it("shows money in EUR and counts with separators", () => {
    expect(formatterFor("total_cost").short(1_305_550)).toBe("€1.3M");
    expect(formatterFor("hourly_wage").full(16.51)).toBe("€16.51");
    expect(formatterFor("orders").full(18139)).toBe("18,139");
    expect(formatterFor("orders").short(18139)).toBe("18.1K");
    expect(formatterFor("solve_seconds").full(0.3942)).toBe("0.39");
  });
  it("names weekdays, months, dates and setups", () => {
    expect(categoryText("dow", 0)).toBe("Sun");
    expect(categoryText("day_of_week", 7)).toBe("Sun");
    expect(categoryText("isodow", 1)).toBe("Mon");
    expect(categoryText("month", 12)).toBe("Dec");
    expect(categoryText("date", "2023-12-23")).toBe("Dec 23");
    expect(categoryText("month", "2023-01")).toBe("Jan 2023");
    expect(categoryText("setup", "r5_ensembles:r5_gbm_tft5")).toBe("r5_gbm_tft5");
    expect(categoryText("year", 2023)).toBe("2023");
  });
});

describe("plotted data", () => {
  it("pivots a series column into one key per value, in first-seen order", () => {
    const rows = WH.flatMap((w) => [2022, 2023].map((y) => ({ warehouse: w, year: y, total: y - 2000 })));
    const { data, keys } = plotted(rows, { type: "bar", x: "warehouse", y: ["total"], series: "year" });
    expect(keys).toEqual(["2022", "2023"]);
    expect(data[0]).toEqual({ warehouse: "Prague_1", 2022: 22, 2023: 23 });
  });
  it("orders a dated line oldest first and caps bars", () => {
    const line = plotted([{ d: "2024-01-02", v: 2 }, { d: "2024-01-01", v: 1 }], { type: "line", x: "d", y: ["v"] });
    expect(line.data.map((r) => r.d)).toEqual(["2024-01-01", "2024-01-02"]);
    const bars = plotted(Array.from({ length: 30 }, (_, i) => ({ k: `k${i}`, v: i })), { type: "bar", x: "k", y: ["v"] });
    expect(bars.data).toHaveLength(15);
    const days = plotted([{ isodow: 3, v: 1 }, { isodow: 1, v: 2 }], { type: "bar", x: "isodow", y: ["v"] });
    expect(days.data.map((r) => r.isodow)).toEqual([1, 3]);
  });
});

describe("chart layout rules", () => {
  it("puts a measure on a very different scale on the right axis", () => {
    const data = [{ orders: 10_000, snow: 3 }, { orders: 9_000, snow: 0 }];
    expect([...rightAxis(data, ["orders", "snow"])]).toEqual(["snow"]);
    expect(rightAxis(data, ["orders"]).size).toBe(0);
  });
  it("lays bars on their side when there are many or labels are long", () => {
    expect(horizontalBars(WH.map((w) => ({ w })), "w")).toBe(false);
    expect(horizontalBars(Array.from({ length: 9 }, (_, i) => ({ w: `w${i}` })), "w")).toBe(true);
    expect(horizontalBars([{ s: "r5_young_ablation:lgbm_trend_only_s1" }], "s")).toBe(true);
  });
  it("highlights the largest bar, averages WMAPE and labels a line's peak and latest", () => {
    const rows = [{ v: 1 }, { v: -5 }, { v: 3 }];
    expect(highlighted(rows, "v")).toBe(1);
    expect(average([{ wmape: 0.04 }, { wmape: 0.06 }], "wmape")).toBeCloseTo(0.05);
    expect(average([{ orders: 1 }, { orders: 2 }], "orders")).toBeNull();
    expect(landmarks([{ v: 1 }, { v: 9 }, { v: 4 }], "v")).toEqual({ peak: 1, latest: 2 });
    expect(landmarks([{ v: 1 }, { v: 2 }], "v")).toBeNull();
  });
  it("shows short tables, toggles long ones and none for tiles", () => {
    expect(tableMode({ type: "bar" }, Array.from({ length: 6 }, () => ({})))).toBe("shown");
    expect(tableMode({ type: "bar" }, Array.from({ length: 7 }, () => ({})))).toBe("toggle");
    expect(tableMode({ type: "tiles" }, [{}])).toBe("none");
  });
});

describe("multiples, heatmap and scatter", () => {
  const rows = WH.flatMap((w, i) => ["2024-02-01", "2024-01-01"].map((m, j) => ({ month: m, warehouse: w, orders: i * 10 + j })));
  it("splits multiples per series on one shared scale", () => {
    const f = facets(rows, { type: "multiples", x: "month", y: ["orders"], series: "warehouse" });
    expect(f.facets.map((x) => x.name)).toEqual(WH);
    expect(f.facets[0]?.rows.map((r) => r.month)).toEqual(["2024-01-01", "2024-02-01"]);
    expect(f.domain).toEqual([0, 21]);
  });
  it("lays a heatmap out as series rows by x columns", () => {
    const g = grid(rows, { type: "heatmap", x: "month", y: ["orders"], series: "warehouse" });
    expect(g.columns).toEqual(["2024-01-01", "2024-02-01"]);
    expect(g.rows).toEqual(WH);
    expect(g.value("Brno_1", "2024-02-01")).toBe(10);
    expect([g.min, g.max]).toEqual([0, 21]);
    expect(heat(null, 0, 1)).toBe("transparent");
    expect(heat(-1, -2, 2)).toContain("--chart-8");
    expect(heat(1, -2, 2)).toContain("--chart-1");
  });
  it("groups scatter points by series and drops non-numeric points", () => {
    const pts = [{ snow: 0, orders: 1, wh: "a" }, { snow: 2, orders: 3, wh: "b" }, { snow: null, orders: 3, wh: "b" }];
    expect(scatterGroups(pts, { type: "scatter", x: "snow", y: ["orders"] })[0]?.points).toHaveLength(2);
    expect(scatterGroups(pts, { type: "scatter", x: "snow", y: ["orders"], series: "wh" }).map((g) => g.name)).toEqual(["a", "b"]);
  });
});

describe("waterfall", () => {
  const chart = { type: "waterfall" as const, x: "step", y: ["orders"] };
  const rows = [
    { step: "Recent level", orders: 1000 },
    { step: "Holidays", orders: -300 },
    { step: "Calendar", orders: 100 },
    { step: "Final forecast", orders: 800 },
  ];
  it("floats each step from the running total and anchors the totals at the floor", () => {
    const { steps, domain } = waterfall(rows, chart);
    expect(steps.map((s) => s.kind)).toEqual(["total", "down", "up", "total"]);
    expect(steps[1]?.range).toEqual([700, 1000]);
    expect(steps.map((s) => s.after)).toEqual([1000, 700, 800, 800]);
    expect(steps[2]?.range).toEqual([700, 800]);
    const floor = domain[0];
    expect(floor).toBeGreaterThan(0);
    expect(floor).toBeLessThan(700);
    expect(steps[0]?.range).toEqual([floor, 1000]);
    expect(steps[3]?.range).toEqual([floor, 800]);
    expect(domain[1]).toBeGreaterThan(1000);
  });
  it("draws nothing without at least two numbers", () => {
    expect(waterfall([{ step: "a", orders: 1 }], chart).steps).toEqual([]);
  });
});
