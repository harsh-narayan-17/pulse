import { describe, expect, it } from "vitest";

import type { Task } from "@/lib/api/types";

import { EMPTY_SCHEDULE, placementOf, samePlacement, scheduleOf } from "./schedule-fields";

describe("placementOf (schedule choice -> API body)", () => {
  it("lets the server resolve Today and Tomorrow in the user's timezone", () => {
    expect(placementOf({ ...EMPTY_SCHEDULE, mode: "today" })).toEqual({
      schedule: "today",
      due_time: null,
    });
    expect(placementOf({ ...EMPTY_SCHEDULE, mode: "tomorrow", time: "09:30" })).toEqual({
      schedule: "tomorrow",
      due_time: "09:30",
    });
  });

  it("drops any time for Someday", () => {
    expect(placementOf({ ...EMPTY_SCHEDULE, mode: "someday", time: "09:30" })).toEqual({
      schedule: "someday",
    });
  });

  it("sends a picked date as-is", () => {
    expect(placementOf({ ...EMPTY_SCHEDULE, mode: "date", date: "2027-02-01" })).toEqual({
      due_date: "2027-02-01",
      due_time: null,
    });
  });
});

describe("scheduleOf (task -> form)", () => {
  const base = { priority: "high", due_date: null, due_time: null, manual_bucket: null } as const;

  it("shows a dated task as a picked date", () => {
    const task = { ...base, due_date: "2027-01-08", due_time: "10:00" } as unknown as Task;
    expect(scheduleOf(task)).toEqual({
      mode: "date",
      date: "2027-01-08",
      time: "10:00",
      priority: "high",
    });
  });

  it("shows an undated task in its bucket", () => {
    const task = { ...base, manual_bucket: "tomorrow" } as unknown as Task;
    expect(scheduleOf(task).mode).toBe("tomorrow");
  });

  it("only treats date and time changes as a new placement", () => {
    const a = { ...EMPTY_SCHEDULE, mode: "date" as const, date: "2027-01-08" };
    expect(samePlacement(a, { ...a, priority: "high" })).toBe(true);
    expect(samePlacement(a, { ...a, time: "10:00" })).toBe(false);
  });
});
