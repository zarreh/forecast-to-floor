import { describe, expect, it } from "vitest";

import { COST_COLOR, familyColor, FAMILIES, familyOf, seriesColor } from "./palette";

describe("palette", () => {
  it("gives every family its own stable chart colour, never the holiday amber", () => {
    const colors = FAMILIES.map((f) => familyColor(f));
    expect(new Set(colors).size).toBe(FAMILIES.length);
    expect(colors).not.toContain("var(--chart-3)");
    expect(familyColor("ensemble")).toBe("var(--chart-1)");
    expect(familyColor("LightGBM")).toBe(familyColor("lightgbm"));
    expect(familyColor("unknown")).toBe("var(--chart-muted)");
  });

  it("keeps categorical series and cost components off the holiday colour", () => {
    expect(Array.from({ length: 7 }, (_, i) => seriesColor(i))).not.toContain("var(--chart-3)");
    expect(Object.values(COST_COLOR)).not.toContain("var(--chart-3)");
  });

  it("guesses a family from a setup label", () => {
    expect(familyOf("r2:xgb_tuned")).toBe("xgboost");
    expect(familyOf("r5:blend_top3")).toBe("ensemble");
  });
});
