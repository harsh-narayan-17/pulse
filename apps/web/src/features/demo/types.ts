/**
 * Sample-data shapes for the Statistics screen, until it moves to the API in Phase 8.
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
