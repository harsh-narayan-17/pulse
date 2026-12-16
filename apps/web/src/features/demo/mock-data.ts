import type { Activity, Routine, Task, TodayActivity } from "./types";

/** Sample workspace shown until the real routines/tasks APIs land (Phases 4–5). */

export const MOCK_ROUTINES: Routine[] = [
  { id: "r-daily", name: "Personal Development", description: "Growth" },
];

export const MOCK_ACTIVITIES: Activity[] = [
  {
    id: "a-read",
    routineId: "r-daily",
    name: "Read 10 pages",
    icon: "book-open",
    recurrence: { type: "daily" },
    active: true,
  },
  {
    id: "a-workout",
    routineId: "r-daily",
    name: "Workout",
    icon: "dumbbell",
    recurrence: { type: "weekly_target", timesPerWeek: 3 },
    active: true,
    weekCompleted: 2,
  },
  {
    id: "a-journal",
    routineId: "r-daily",
    name: "Journal",
    icon: "notebook-pen",
    recurrence: { type: "daily" },
    active: true,
  },
  {
    id: "a-meditate",
    routineId: "r-daily",
    name: "Meditate",
    icon: "brain",
    recurrence: { type: "weekdays", days: [0, 2, 5] },
    active: true,
  },
  {
    id: "a-finance",
    routineId: "r-daily",
    name: "Review finances",
    icon: "wallet",
    recurrence: { type: "weekly", day: 1 },
    active: false,
  },
  {
    id: "a-water",
    routineId: "r-daily",
    name: "Water plants",
    icon: "droplet",
    recurrence: { type: "monthly", dayOfMonth: 1 },
    active: true,
  },
];

export const MOCK_TODAY: TodayActivity[] = [
  { activityId: "a-read", done: true, tag: "10p" },
  { activityId: "a-journal", done: true, tag: "Daily" },
  { activityId: "a-meditate", done: true, tag: "10m" },
  { activityId: "a-workout", done: false, tag: "3x/wk" },
];

export const MOCK_TASKS: Task[] = [
  {
    id: "t-tax",
    title: "Submit tax documents",
    bucket: "today",
    priority: "high",
    done: false,
    backlogFrom: "2026-12-14",
  },
  {
    id: "t-fridge",
    title: "Fix fridge leak",
    bucket: "today",
    priority: "normal",
    done: false,
    backlogFrom: "2026-12-13",
  },
  {
    id: "t-standup",
    title: "Morning standup",
    bucket: "today",
    time: "09:30",
    priority: "normal",
    done: true,
  },
  {
    id: "t-review",
    title: "Q4 performance review",
    bucket: "today",
    time: "11:00",
    priority: "high",
    done: false,
  },
  {
    id: "t-dentist",
    title: "Call dentist for appointment",
    bucket: "today",
    priority: "normal",
    done: false,
  },
  {
    id: "t-grocery",
    title: "Pick up groceries",
    bucket: "today",
    time: "17:30",
    priority: "low",
    done: false,
  },
  {
    id: "t-lisa",
    title: "Weekly sync with Lisa",
    bucket: "tomorrow",
    time: "10:00",
    priority: "normal",
    done: false,
  },
  {
    id: "t-dryclean",
    title: "Pick up dry cleaning",
    bucket: "tomorrow",
    priority: "normal",
    done: false,
  },
  {
    id: "t-ux",
    title: "Review UX research doc",
    bucket: "tomorrow",
    time: "15:00",
    priority: "normal",
    done: false,
  },
  {
    id: "t-japanese",
    title: "Learn basic Japanese phrases",
    bucket: "someday",
    priority: "low",
    done: false,
  },
  {
    id: "t-garage",
    title: "Organize the garage",
    bucket: "someday",
    priority: "normal",
    done: false,
  },
];

/** Routine completion level (0–4) for each day of the month so far, day 1 first. */
export const MOCK_MONTH_LEVELS: number[] = [
  3, 4, 4, 2, 3, 1, 3, 4, 4, 3, 2, 4, 4, 2, 3, 2, 4, 4, 3, 2, 3, 4, 4, 3, 2, 4, 3, 4, 4, 3, 2,
];

export const MOCK_ROUTINE_TREND = [
  { label: "Mon", value: 80 },
  { label: "Tue", value: 100 },
  { label: "Wed", value: 60 },
  { label: "Thu", value: 90 },
  { label: "Fri", value: 75 },
  { label: "Sat", value: 85 },
  { label: "Sun", value: 40 },
];

export const MOCK_TASK_TREND = [
  { label: "Mon", value: 3 },
  { label: "Tue", value: 5 },
  { label: "Wed", value: 2 },
  { label: "Thu", value: 6 },
  { label: "Fri", value: 4 },
  { label: "Sat", value: 1 },
  { label: "Sun", value: 3 },
];

export interface ActivityStat {
  activityId: string;
  completion: number;
  streak: number;
  /** Last 7 days, oldest first: true = done, false = missed, null = not scheduled. */
  history: (boolean | null)[];
}

export const MOCK_ACTIVITY_STATS: ActivityStat[] = [
  {
    activityId: "a-read",
    completion: 92,
    streak: 12,
    history: [true, true, true, false, true, true, true],
  },
  {
    activityId: "a-workout",
    completion: 67,
    streak: 2,
    history: [true, null, true, null, false, null, null],
  },
  {
    activityId: "a-journal",
    completion: 86,
    streak: 5,
    history: [true, false, true, true, true, true, true],
  },
  {
    activityId: "a-meditate",
    completion: 100,
    streak: 9,
    history: [true, null, true, null, null, true, null],
  },
  {
    activityId: "a-water",
    completion: 100,
    streak: 3,
    history: [null, null, null, null, null, null, true],
  },
];
