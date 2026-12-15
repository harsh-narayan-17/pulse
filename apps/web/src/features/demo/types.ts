/**
 * View models for the app screens. Phase 3 fills them from mock data; Phases 4–5 map
 * API responses onto the same shapes.
 */

export type Recurrence =
  | { type: "daily" }
  | { type: "weekdays"; days: number[] } // 0 = Monday … 6 = Sunday
  | { type: "weekly_target"; timesPerWeek: number }
  | { type: "weekly"; day: number }
  | { type: "monthly"; dayOfMonth: number };

export interface Activity {
  id: string;
  routineId: string;
  name: string;
  icon: string;
  recurrence: Recurrence;
  active: boolean;
  /** For weekly targets: completions so far this week. */
  weekCompleted?: number;
}

export interface Routine {
  id: string;
  name: string;
  description?: string;
}

export interface TodayActivity {
  activityId: string;
  done: boolean;
  /** Mono tag on the right, e.g. "Daily", "2/3", "Mon". */
  tag: string;
}

export type TaskBucket = "today" | "tomorrow" | "someday";
export type Priority = "low" | "normal" | "high";

export interface Task {
  id: string;
  title: string;
  description?: string;
  bucket: TaskBucket;
  /** "HH:MM" 24h, optional. */
  time?: string;
  priority: Priority;
  done: boolean;
  /** Date (YYYY-MM-DD) it was originally scheduled for, when it rolled into backlog. */
  backlogFrom?: string;
}

export const WEEKDAYS = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
];

export function describeRecurrence(recurrence: Recurrence): string {
  switch (recurrence.type) {
    case "daily":
      return "Daily";
    case "weekdays":
      return recurrence.days.map((d) => WEEKDAYS[d]).join(", ");
    case "weekly_target":
      return `${recurrence.timesPerWeek} times per week`;
    case "weekly":
      return `Weekly · ${WEEKDAYS[recurrence.day]}s`;
    case "monthly":
      return `Monthly · ${ordinal(recurrence.dayOfMonth)} of month`;
  }
}

export function ordinal(n: number): string {
  const suffix = ["th", "st", "nd", "rd"];
  const v = n % 100;
  return n + (suffix[(v - 20) % 10] ?? suffix[v] ?? suffix[0]!);
}

export function formatClock(time: string): string {
  const [h = 0, m = 0] = time.split(":").map(Number);
  const suffix = h >= 12 ? "PM" : "AM";
  const hour = h % 12 === 0 ? 12 : h % 12;
  return `${String(hour).padStart(2, "0")}:${String(m).padStart(2, "0")} ${suffix}`;
}
