import { describe, expect, it } from "vitest";

import { toWireMessages } from "./history";
import { parsePayload, pivot, setupLabels, toolLabel, toVisual } from "./toolVisual";

const j = (o: unknown) => JSON.stringify(o);

describe("parsePayload", () => {
  it("reads JSON strings, objects and MCP-style text parts", () => {
    expect(parsePayload(j({ kind: "table" }))?.kind).toBe("table");
    expect(parsePayload({ kind: "bar" })?.kind).toBe("bar");
    expect(parsePayload([{ type: "text", text: j({ kind: "error", message: "x" }) }])?.kind).toBe("error");
    expect(parsePayload("not json")).toBeNull();
  });
});

describe("toVisual", () => {
  it("maps a table, keeping the full row count", () => {
    const v = toVisual("get_model_leaderboard", j({ kind: "table", rows: [{ setup: "a:b", wmape_mean: 0.05 }], n_rows: 30 }));
    expect(v).toMatchObject({ type: "table", title: "Backtest leaderboard", columns: ["setup", "wmape_mean"], total: 30 });
  });

  it("maps a table with a drawable chart spec to a query visual with its own title and SQL", () => {
    const rows = [{ dow: 0, avg_orders: 5235 }, { dow: 1, avg_orders: 5469 }];
    const chart = { type: "bar", x: "dow", y: ["avg_orders"] };
    const v = toVisual("run_sql", j({ kind: "table", title: "Weekday orders", chart, sql: "SELECT 1", rows }));
    expect(v).toMatchObject({ type: "query", title: "Weekday orders", chart, sql: "SELECT 1", total: 2 });
    // A spec naming a column the rows don't have falls back to the plain table.
    const bad = toVisual("run_sql", j({ kind: "table", chart: { type: "bar", x: "weekday", y: ["avg_orders"] }, rows }));
    expect(bad).toMatchObject({ type: "table", title: "Query result" });
  });

  it("maps a timeseries to a line with holidays", () => {
    const v = toVisual(
      "get_actual_orders",
      j({ kind: "timeseries", x: "date", y: ["orders"], warehouse: "Brno_1", rows: [{ date: "2024-01-01", orders: 5, holiday_name: "New Year" }] }),
    );
    expect(v).toMatchObject({ type: "line", title: "Daily orders · Brno_1", holidayKey: "holiday_name", actualFirst: true });
  });

  it("maps a forecast to a line with its band", () => {
    const v = toVisual("get_forecast", j({ kind: "forecast", x: "date", y: ["yhat"], band: ["p10", "p90"], rows: [], model: "r:m" }));
    expect(v).toMatchObject({ type: "line", band: { lo: "p10", hi: "p90" }, subtitle: "Model r:m" });
    if (v?.type === "line") expect(v.series[0]?.label).toBe("Forecast");
  });

  it("pivots backtest rows to an actual line plus one line per setup", () => {
    const rows = [
      { setup: "r1:lightgbm", date: "d1", y: 10, yhat: 11 },
      { setup: "r1:tft", date: "d1", y: 10, yhat: 9 },
      { setup: "r1:lightgbm", date: "d2", y: 12, yhat: 12 },
    ];
    const v = toVisual("get_backtest_series", j({ kind: "backtest", x: "date", y: "yhat", actual: "y", series: "setup", rows }));
    expect(v?.type).toBe("line");
    if (v?.type !== "line") return;
    expect(v.series.map((s) => s.key)).toEqual(["__actual", "r1:lightgbm", "r1:tft"]);
    expect(v.series.map((s) => s.label)).toEqual(["Actual", "lightgbm", "tft"]);
    expect(v.rows).toEqual([
      { date: "d1", "r1:lightgbm": 11, "r1:tft": 9, __actual: 10 },
      { date: "d2", "r1:lightgbm": 12, __actual: 12 },
    ]);
  });

  it("maps grouped bars (percent) and feature-importance bars (horizontal)", () => {
    const g = toVisual(
      "compare_models",
      j({ kind: "grouped_bar", x: "key", y: "wmape", series: "setup", breakdown: "day_type", rows: [{ setup: "a:x", key: "holiday", wmape: 0.08 }] }),
    );
    expect(g).toMatchObject({ type: "bars", horizontal: false, format: "pct", title: "WMAPE by day type" });
    const b = toVisual("get_feature_importance", j({ kind: "bar", x: "feature", y: "importance", rows: [{ feature: "lag7", importance: 0.1 }] }));
    expect(b).toMatchObject({ type: "bars", horizontal: true, format: "pct", category: "feature" });
  });

  it("maps staffing, what-if and error payloads, and skips the schema", () => {
    expect(toVisual("get_staffing_plan", j({ kind: "staffing", rows: [], plans: [] }))?.type).toBe("staffing");
    const wi = { kind: "what_if", baseline: {}, scenario: {}, delta: {}, period: ["a", "b"], request: {} };
    expect(toVisual("run_staffing_what_if", j(wi))?.type).toBe("what_if");
    expect(toVisual("run_staffing_what_if", j({ kind: "what_if" }))).toBeNull();
    expect(toVisual("get_forecast", j({ kind: "error", message: "No final forecast" }))).toMatchObject({
      type: "error",
      message: "No final forecast",
    });
    expect(toVisual("describe_tables", j({ kind: "schema", tables: [] }))).toBeNull();
  });
});

describe("helpers", () => {
  it("pivots long rows to wide rows in first-seen order", () => {
    const out = pivot(
      [
        { k: "b", s: "x", v: 1 },
        { k: "a", s: "y", v: 2 },
        { k: "b", s: "y", v: 3 },
      ],
      "k",
      "s",
      "v",
    );
    expect(out.columns).toEqual(["x", "y"]);
    expect(out.rows).toEqual([
      { k: "b", x: 1, y: 3 },
      { k: "a", y: 2 },
    ]);
  });

  it("shortens setup labels unless names collide", () => {
    expect(setupLabels(["r1:a", "r2:b"])).toEqual({ "r1:a": "a", "r2:b": "b" });
    expect(setupLabels(["r1:a", "r2:a"])).toEqual({ "r1:a": "r1:a", "r2:a": "r2:a" });
  });

  it("labels known tools and humanizes unknown ones", () => {
    expect(toolLabel("get_model_leaderboard")).toBe("Reading the leaderboard");
    expect(toolLabel("some_new_tool")).toBe("Some new tool");
  });
});

describe("toWireMessages", () => {
  it("converts LangChain thread messages to AG-UI messages", () => {
    const out = toWireMessages([
      { id: "1", role: "human", content: "hi" },
      { id: "2", role: "ai", content: "", tool_calls: [{ id: "c1", name: "list_warehouses", args: {} }] },
      { id: "3", role: "tool", content: '{"kind":"table"}', tool_call_id: "c1", name: "list_warehouses" },
      { id: "4", role: "ai", content: [{ type: "text", text: "<think>hmm</think>Seven." }] },
    ]);
    expect(out).toEqual([
      { id: "1", role: "user", content: "hi" },
      { id: "2", role: "assistant", content: "", toolCalls: [{ id: "c1", type: "function", function: { name: "list_warehouses", arguments: "{}" } }] },
      { id: "3", role: "tool", content: '{"kind":"table"}', toolCallId: "c1" },
      { id: "4", role: "assistant", content: "Seven." },
    ]);
  });
});
