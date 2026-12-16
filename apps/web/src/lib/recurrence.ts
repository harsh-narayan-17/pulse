import type { IsoWeekday, Recurrence, RecurrenceType } from "@/lib/api/types";

/** ISO order: index 0 is Monday (1). */
export const ISO_WEEKDAYS: { value: IsoWeekday; long: string; short: string }[] = [
  { value: 1, long: "Monday", short: "Mon" },
  { value: 2, long: "Tuesday", short: "Tue" },
  { value: 3, long: "Wednesday", short: "Wed" },
  { value: 4, long: "Thursday", short: "Thu" },
  { value: 5, long: "Friday", short: "Fri" },
  { value: 6, long: "Saturday", short: "Sat" },
  { value: 7, long: "Sunday", short: "Sun" },
];

export const RECURRENCE_OPTIONS: { value: RecurrenceType; label: string; hint: string }[] = [
  { value: "daily", label: "Daily", hint: "Every day." },
  { value: "weekdays", label: "Selected weekdays", hint: "Only on the days you pick." },
  {
    value: "times_per_week",
    label: "Flexible weekly frequency",
    hint: "Any days, until the weekly target is met.",
  },
  { value: "weekly", label: "Weekly", hint: "Once each week (Monday to Sunday), any day." },
  { value: "monthly", label: "Monthly", hint: "Once each calendar month, any day." },
];

export function defaultRecurrence(type: RecurrenceType): Recurrence {
  switch (type) {
    case "daily":
      return { type };
    case "weekdays":
      return { type, weekdays: [1, 3, 5] };
    case "times_per_week":
      return { type, target_count: 3 };
    case "weekly":
      return { type, interval: 1 };
    case "monthly":
      return { type, interval: 1 };
  }
}

/** Human summary, e.g. "Daily", "Monday, Wednesday, Saturday", "3 times per week". */
export function describeRecurrence(recurrence: Recurrence): string {
  switch (recurrence.type) {
    case "daily":
      return "Daily";
    case "weekdays": {
      const days = [...recurrence.weekdays].sort();
      if (days.length === 7) return "Every day";
      if (days.join() === "1,2,3,4,5") return "Weekdays";
      if (days.join() === "6,7") return "Weekends";
      return days.map((d) => ISO_WEEKDAYS[d - 1]!.long).join(", ");
    }
    case "times_per_week":
      return recurrence.target_count === 1
        ? "Once per week"
        : recurrence.target_count === 2
          ? "Twice per week"
          : `${recurrence.target_count} times per week`;
    case "weekly":
      return "Weekly · any day";
    case "monthly":
      return "Monthly · any day";
  }
}
