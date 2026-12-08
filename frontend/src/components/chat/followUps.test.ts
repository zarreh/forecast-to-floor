import { describe, expect, it } from "vitest";

import { followUps, promptText } from "./followUps";
import { CATEGORY_ORDER, PROMPTS, promptsFor } from "./prompts";

describe("prompt library", () => {
  it("has unique ids and texts", () => {
    expect(new Set(PROMPTS.map((p) => p.id)).size).toBe(PROMPTS.length);
    expect(new Set(PROMPTS.map((p) => p.text)).size).toBe(PROMPTS.length);
  });

  it("leads a section page with its own prompts, beyond-dashboard ones first", () => {
    const list = promptsFor("/staffing");
    expect(list).toHaveLength(5);
    expect(list.slice(0, 3).every((p) => p.category === "staffing")).toBe(true);
    expect(list[0]?.beyond).toBe(true);
    expect(promptsFor("/forecast")[0]?.category).toBe("forecast");
  });

  it("mixes every category on the Overview", () => {
    const cats = promptsFor("/", 4).map((p) => p.category);
    expect([...cats].sort()).toEqual([...CATEGORY_ORDER].sort());
  });
});

describe("follow-ups", () => {
  it("swaps the warehouse of the answer into the suggestions", () => {
    const out = followUps([{ toolName: "get_forecast", args: { warehouse: "Brno_1" } }], "What does the forecast look like for Brno_1?");
    expect(out[0]).toBe("What happens to staffing cost if demand is 10% higher at Brno_1?");
    expect(out[1]).toBe(promptText("d_weekday")?.replace("Budapest_1", "Brno_1"));
  });

  it("puts the latest tool first, de-duplicates and caps the list", () => {
    const out = followUps(
      [
        { toolName: "get_model_leaderboard", args: {} },
        { toolName: "compare_models", args: { setups: ["lightgbm"], breakdown: "day_type" } },
        { toolName: "compare_models", args: { setups: ["tft"], breakdown: "warehouse" } },
      ],
      "anything",
    );
    expect(out).toEqual([promptText("m_features"), promptText("m_winner"), promptText("m_holidays")]);
  });

  it("never repeats the question just asked and ignores unknown tools", () => {
    const asked = promptText("s_whatif") as string;
    const out = followUps([{ toolName: "get_roster", args: { warehouse: "Prague_1" } }, { toolName: "mystery" }], ` ${asked.toUpperCase()} `);
    expect(out).not.toContain(asked);
    expect(followUps([{ toolName: "mystery" }], "x")).toEqual([]);
  });
});
