import { describe, expect, it } from "vitest";

import { formatClock, formatDateOnly } from "./dates";

describe("formatDateOnly", () => {
  it("never shifts a calendar date by the browser's timezone", () => {
    // TZ is Pacific/Honolulu (UTC-10) in this suite: new Date("2027-01-08") would be the 7th.
    expect(formatDateOnly("2027-01-08")).toBe("Fri, Jan 8");
    expect(formatDateOnly("2027-01-01", { month: "short", day: "numeric" })).toBe("Jan 1");
    expect(formatDateOnly("2028-02-29", { month: "long", day: "numeric" })).toBe("February 29");
  });
});

describe("formatClock", () => {
  it.each([
    ["00:00", "12:00 AM"],
    ["09:05", "09:05 AM"],
    ["12:00", "12:00 PM"],
    ["17:30", "05:30 PM"],
    ["23:59", "11:59 PM"],
  ])("%s -> %s", (input, expected) => {
    expect(formatClock(input)).toBe(expected);
  });
});
