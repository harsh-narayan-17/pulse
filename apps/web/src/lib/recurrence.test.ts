import { describe, expect, it } from "vitest";

import type { Recurrence } from "@/lib/api/types";

import { defaultRecurrence, describeRecurrence } from "./recurrence";

describe("describeRecurrence", () => {
  it.each([
    [{ type: "daily" }, "Daily"],
    [{ type: "weekdays", weekdays: [1, 2, 3, 4, 5] }, "Weekdays"],
    [{ type: "weekdays", weekdays: [6, 7] }, "Weekends"],
    [{ type: "weekdays", weekdays: [1, 2, 3, 4, 5, 6, 7] }, "Every day"],
    [{ type: "weekdays", weekdays: [1, 3, 6] }, "Monday, Wednesday, Saturday"],
    [{ type: "times_per_week", target_count: 3 }, "3 times per week"],
    [{ type: "weekly", interval: 1 }, "Weekly · any day"],
    [{ type: "monthly", interval: 1 }, "Monthly · any day"],
  ] satisfies [Recurrence, string][])("%j -> %s", (recurrence, expected) => {
    expect(describeRecurrence(recurrence)).toBe(expected);
  });

  it("has a valid default for every type", () => {
    for (const type of ["daily", "weekdays", "times_per_week", "weekly", "monthly"] as const) {
      expect(defaultRecurrence(type).type).toBe(type);
    }
  });
});
