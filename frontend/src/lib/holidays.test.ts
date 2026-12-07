import { describe, expect, it } from "vitest";

import { holidayNames, holidaysFromRows, withHolidayNames } from "./holidays";

describe("holidayNames", () => {
  const days = ["2024-03-28", "2024-03-29", "2024-03-30"];
  it("matches daily points exactly and ignores holidays off the chart", () => {
    const m = holidayNames(
      [
        { date: "2024-03-29", name: "Good Friday" },
        { date: "2024-05-01", name: "Labour Day" },
      ],
      days,
      1,
    );
    expect([...m.entries()]).toEqual([["2024-03-29", ["Good Friday"]]]);
  });

  it("puts a holiday on its Monday-labelled week and merges names, once each", () => {
    const m = holidayNames(
      [
        { date: "2024-03-29", name: "Good Friday" },
        { date: "2024-03-29", name: "Good Friday" },
        { date: "2024-03-30", name: "Easter Saturday" },
        { date: "2024-04-01", name: "Easter Monday" },
      ],
      ["2024-03-25", "2024-04-01"],
      7,
    );
    expect(m.get("2024-03-25")).toEqual(["Good Friday", "Easter Saturday"]);
    expect(m.get("2024-04-01")).toEqual(["Easter Monday"]);
  });
});

describe("holiday helpers", () => {
  it("collects named rows only", () => {
    expect(holidaysFromRows([{ date: "2024-01-01", holiday_name: "New Year" }, { date: "2024-01-02", holiday_name: null }])).toEqual([
      { date: "2024-01-01", name: "New Year" },
    ]);
  });
  it("appends names to the label", () => {
    expect(withHolidayNames("Mar 29", ["Good Friday"])).toBe("Mar 29 · Good Friday");
    expect(withHolidayNames("Mar 29", undefined)).toBe("Mar 29");
  });
});
