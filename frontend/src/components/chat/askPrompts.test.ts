import { describe, expect, it } from "vitest";

import { backtestPrompt, comparePrompt, forecastPrompt, whatIfPrompt } from "./askPrompts";

describe("card prompts", () => {
  it("uses the checked library wording with the card's warehouse", () => {
    expect(forecastPrompt("Brno_1")).toBe("What does the forecast look like for Brno_1?");
  });

  it("names the default setups or lists the picked ones", () => {
    expect(comparePrompt(null, "Day type", "tuning")).toBe("Compare the best model of each family by day type on the tuning origins. Where is the biggest gap?");
    expect(comparePrompt(["r1:a", "r2:b", "r3:c"], "Warehouse", "confirm")).toContain("Compare r1:a, r2:b and r3:c by warehouse on the confirm origins");
  });

  it("caps a backtest window at four setups", () => {
    const q = backtestPrompt(["a", "b", "c", "d", "e"], "2023-05-15", "Prague_1");
    expect(q).toContain("a, b, c and d at the 2023-05-15 origin in Prague_1");
    expect(q).not.toContain("e at");
  });

  it("turns changed what-if settings into a question", () => {
    expect(whatIfPrompt(["Prague_1"], [])).toBe("What happens to staffing cost if demand is 10% higher at Prague_1?");
    expect(
      whatIfPrompt(["Brno_1", "Munich_1"], [
        { key: "demand_multiplier", value: 0.85 },
        { key: "max_overtime_hours", value: 1 },
      ]),
    ).toBe("What happens to staffing cost at Brno_1 and Munich_1 if demand is 15% lower and overtime is capped at 1 hour per shift?");
  });
});
