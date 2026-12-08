import { describe, expect, it } from "vitest";

import { contextItems, contextSummary } from "./pageContext";

describe("page context", () => {
  it("is empty without a page", () => {
    expect(contextItems([])).toEqual([]);
    expect(contextSummary([])).toBeNull();
  });

  it("describes the page, then each card's selection, skipping empty values", () => {
    const items = contextItems([
      { page: "Model Lab", selection: { split: "tuning" } },
      { page: "Model Lab", label: "backtest window", selection: { origin: "2023-05-15", warehouse: "Prague_1", setup: undefined } },
      { page: "Model Lab", label: "feature importance", selection: { setup: "" } },
    ]);
    expect(items).toEqual([
      { description: "page", value: "the Model Lab page" },
      { description: "selection", value: "split tuning" },
      { description: "backtest window", value: "backtest window: origin 2023-05-15, warehouse Prague_1" },
    ]);
  });

  it("stays within the server's limits and ignores entries from another page", () => {
    const items = contextItems([
      { page: "Forecast", selection: { warehouse: "Munich_1" } },
      { page: "Staffing", selection: { plan: "stochastic" } },
      { page: "Forecast", label: "a", selection: { x: "y".repeat(500) } },
      { page: "Forecast", label: "b", selection: { x: 1 } },
      { page: "Forecast", label: "c", selection: { x: 2 } },
    ]);
    expect(items).toHaveLength(4);
    expect(items.every((i) => i.value.length <= 200)).toBe(true);
    expect(items.map((i) => i.value).join()).not.toContain("stochastic");
  });

  it("summarises the view for the composer chip", () => {
    expect(contextSummary([{ page: "Overview" }])).toBe("Overview");
    expect(contextSummary([{ page: "Forecast", selection: { warehouse: "Munich_1" } }])).toBe("Forecast · Munich_1");
  });
});
