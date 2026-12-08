import { describe, expect, it } from "vitest";

import { chatLimits, clampWidth, widthForKey } from "./resize";

describe("chat panel width", () => {
  it("caps the panel at half the viewport, never below the minimum", () => {
    expect(chatLimits(1920)).toMatchObject({ min: 340, max: 760, def: 420 });
    expect(chatLimits(1280).max).toBe(640);
    expect(chatLimits(600)).toMatchObject({ max: 340, def: 340 });
  });

  it("clamps stored widths into the current limits", () => {
    const limits = chatLimits(1280);
    expect(clampWidth(9999, limits)).toBe(640);
    expect(clampWidth(100, limits)).toBe(340);
    expect(clampWidth(500.4, limits)).toBe(500);
  });

  it("maps keys on the left-edge handle", () => {
    const limits = chatLimits(1920);
    expect(widthForKey("ArrowLeft", 420, limits)).toBe(444);
    expect(widthForKey("ArrowRight", 420, limits)).toBe(396);
    expect(widthForKey("ArrowRight", 350, limits)).toBe(340);
    expect(widthForKey("Home", 600, limits)).toBe(340);
    expect(widthForKey("End", 420, limits)).toBe(760);
    expect(widthForKey("Enter", 420, limits)).toBeNull();
  });
});
