import { describe, expect, it } from "vitest";

import { addDays, cell, date, eur, humanize, int, pct, signedEur, signedInt, signedPct, splitSetup, weekStart } from "./format";

describe("number formatters", () => {
  it("formats shares as percentages", () => {
    expect(pct(0.0538)).toBe("5.38%");
    expect(pct(0.0538, 1)).toBe("5.4%");
    expect(pct(null)).toBe("–");
    expect(pct(Number.NaN)).toBe("–");
  });

  it("signs percentages with a true minus and no sign at zero", () => {
    expect(signedPct(0.012)).toBe("+1.2%");
    expect(signedPct(-0.0086, 2)).toBe("−0.86%");
    expect(signedPct(0.00001)).toBe("0.0%");
  });

  it("formats integers and euros", () => {
    expect(int(10355.4)).toBe("10,355");
    expect(signedInt(-3)).toBe("−3");
    expect(signedInt(4)).toBe("+4");
    expect(eur(1234567)).toBe("€1,234,567");
    expect(eur(1234567, { compact: true })).toBe("€1.2M");
    expect(eur(1.234, { cents: true })).toBe("€1.23");
    expect(signedEur(-2500)).toBe("−€2,500");
    expect(eur(undefined)).toBe("–");
  });
});

describe("dates", () => {
  it("formats calendar dates without time-zone drift", () => {
    expect(date("2024-03-15")).toBe("Mar 15, 2024");
    expect(date("2024-03-15", "short")).toBe("Mar 15");
    expect(date("2024-03-15T00:00:00", "month")).toBe("Mar 2024");
  });

  it("finds the Monday of a week and adds days across month ends", () => {
    expect(weekStart("2024-03-17")).toBe("2024-03-11"); // Sunday
    expect(weekStart("2024-03-11")).toBe("2024-03-11"); // Monday
    expect(addDays("2024-02-28", 2)).toBe("2024-03-01"); // leap year
    expect(addDays("2024-03-15", -119)).toBe("2023-11-17");
  });
});

describe("labels and cells", () => {
  it("splits setup labels", () => {
    expect(splitSetup("r3_tuned_xgboost:xgboost_tuned")).toEqual({ round: "r3_tuned_xgboost", name: "xgboost_tuned" });
    expect(splitSetup("lightgbm")).toEqual({ round: "", name: "lightgbm" });
  });

  it("humanizes snake_case keys with acronyms", () => {
    expect(humanize("wmape_mean")).toBe("WMAPE mean");
    expect(humanize("total_cost_p90")).toBe("Total cost P90");
  });

  it("formats table cells by column name", () => {
    expect(cell("wmape_mean", 0.0538)).toBe("5.38%");
    expect(cell("bias_mean", -0.0086)).toBe("−0.86%");
    expect(cell("total_cost", 123456)).toBe("€123,456");
    expect(cell("hourly_wage", 16.51)).toBe("€16.51");
    expect(cell("importance", 0.1209)).toBe("12.1%");
    expect(cell("orders", 9049)).toBe("9,049");
    expect(cell("holiday", true)).toBe("yes");
    expect(cell("holiday_name", null)).toBe("–");
  });
});
