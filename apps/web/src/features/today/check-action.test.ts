import { describe, expect, it } from "vitest";

import type { AgendaItem, Occurrence } from "@/lib/api/types";

import { checkAction } from "./api";

const TODAY = "2027-01-06";

function item(occurrence: Partial<Occurrence>): AgendaItem {
  return {
    activity: { id: "a" } as AgendaItem["activity"],
    occurrence: {
      occurrence_id: "o",
      activity_id: "a",
      date: TODAY,
      period_start: "2027-01-04",
      period_end: "2027-01-10",
      scheduled_date: null,
      target_count: 1,
      completed_count: 0,
      completed_on_date: false,
      completion_dates: [],
      status: "pending",
      ...occurrence,
    },
  };
}

describe("checkAction (what clicking an activity's check does)", () => {
  it("completes an open activity", () => {
    expect(checkAction(item({}), TODAY)).toEqual({ kind: "complete" });
  });

  it("undoes today's completion", () => {
    const done = item({ completed_on_date: true, completion_dates: [TODAY], completed_count: 1 });
    expect(checkAction(done, TODAY)).toEqual({ kind: "reopen", date: TODAY });
  });

  it("keeps counting a weekly goal that isn't met yet", () => {
    const partial = item({ target_count: 3, completed_count: 1, completion_dates: ["2027-01-04"] });
    expect(checkAction(partial, TODAY)).toEqual({ kind: "complete" });
  });

  it("can undo a once-a-week activity done earlier in the week", () => {
    const earlier = item({
      status: "completed",
      completed_count: 1,
      completion_dates: ["2027-01-04"],
    });
    expect(checkAction(earlier, TODAY)).toEqual({ kind: "reopen", date: "2027-01-04" });
  });

  it("does nothing once a multi-day target is met on other days", () => {
    const met = item({
      status: "completed",
      target_count: 2,
      completed_count: 2,
      completion_dates: ["2027-01-04", "2027-01-05"],
    });
    expect(checkAction(met, TODAY).kind).toBe("none");
  });
});
