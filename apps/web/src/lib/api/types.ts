/** Shapes returned by the Pulse API. Keep in sync with apps/api schemas. */

export interface User {
  id: string;
  name: string;
  email: string;
  timezone: string;
  email_verified: boolean;
  created_at: string;
}

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

/** ISO weekday: 1 = Monday … 7 = Sunday. */
export type IsoWeekday = 1 | 2 | 3 | 4 | 5 | 6 | 7;

export type Recurrence =
  | { type: "daily" }
  | { type: "weekdays"; weekdays: IsoWeekday[] }
  | { type: "times_per_week"; target_count: number }
  | { type: "weekly"; interval?: 1 }
  | { type: "monthly"; interval?: 1 };

export type RecurrenceType = Recurrence["type"];

export interface Activity {
  id: string;
  routine_id: string;
  name: string;
  description: string | null;
  icon: string | null;
  recurrence: Recurrence;
  sort_order: number;
  is_active: boolean;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface Routine {
  id: string;
  name: string;
  description: string | null;
  sort_order: number;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
  activities: Activity[];
}

export interface Entitlements {
  plan: "free" | "premium";
  max_active_routines: number | null;
  active_routines: number;
  can_create_routine: boolean;
  multiple_routines: boolean;
  routine_statistics: boolean;
  historical_analytics: boolean;
}

export type OccurrenceStatus = "pending" | "completed" | "missed";

/** One period of an activity (a day, week or month) and its progress. */
export interface Occurrence {
  occurrence_id: string;
  activity_id: string;
  /** The date this state describes (today, or a corrected past day). */
  date: string;
  period_start: string;
  period_end: string;
  scheduled_date: string | null;
  target_count: number;
  completed_count: number;
  completed_on_date: boolean;
  completion_dates: string[];
  status: OccurrenceStatus;
}

export interface AgendaItem {
  activity: Activity;
  occurrence: Occurrence;
}

export interface AgendaRoutine {
  id: string;
  name: string;
  description: string | null;
  items: AgendaItem[];
}

export interface Agenda {
  date: string;
  today: string;
  week_start: string;
  week_end: string;
  routines: AgendaRoutine[];
  summary: { total: number; completed: number };
}

export type TaskBucket = "today" | "tomorrow" | "someday";
export type TaskPriority = "low" | "normal" | "high";
export type TaskState = "current" | "pending" | "completed";
export type TaskSort = "manual" | "due" | "priority" | "created";
/** Resolved by the server in the user's timezone. */
export type TaskSchedule = "today" | "tomorrow" | "someday";

export interface Task {
  id: string;
  title: string;
  description: string | null;
  priority: TaskPriority;
  status: "pending" | "completed";
  /** Derived on the server from the deadline, timezone and now. */
  bucket: TaskBucket;
  is_backlog: boolean;
  is_overdue: boolean;
  /** Local date (YYYY-MM-DD) and time ("HH:MM") of the deadline. */
  due_date: string | null;
  due_time: string | null;
  due_at: string | null;
  manual_bucket: TaskBucket | null;
  sort_order: number;
  completed_at: string | null;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

/** Body for creating or rescheduling: one placement (date, schedule or bucket). */
export interface TaskInput {
  title?: string;
  description?: string | null;
  priority?: TaskPriority;
  due_date?: string | null;
  due_time?: string | null;
  schedule?: TaskSchedule | null;
  bucket?: TaskBucket | null;
}

/** `GET /today`. All counts and placement are computed by the server. */
export interface Today {
  date: string;
  timezone: string;
  week_start: string;
  week_end: string;
  routines: AgendaRoutine[];
  active_routines: { id: string; name: string }[];
  tasks: Task[];
  tomorrow: { date: string; pending: number };
  summary: {
    routines: { total: number; completed: number };
    tasks: { total: number; completed: number; backlog: number };
  };
}

export type StatsRange = "week" | "month";

export interface DateWindow {
  start: string;
  end: string;
}

/** `rate` is completed / expected (0..1); null when nothing was expected. */
export interface RateStat {
  completed: number;
  expected: number;
  rate: number | null;
}

export interface StreakStat {
  length: number;
  start: string | null;
  end: string | null;
}

/** `GET /statistics/summary` (every plan): this week so far. */
export interface StatsSummary {
  today: string;
  window: DateWindow;
  routine_completion: RateStat;
  tasks_completed: number;
}

export interface ActivityStats {
  id: string;
  name: string;
  icon: string | null;
  recurrence: Recurrence;
  is_active: boolean;
  archived: boolean;
  /** "day": daily / selected weekdays; "period": per week or month. */
  measure: "day" | "period";
  completion: RateStat;
  current_streak: StreakStat;
  longest_streak: StreakStat;
  history: { date: string; state: "done" | "missed" | "pending" | null }[];
  recent_periods: RateStat;
  current_completed: number | null;
  current_target: number | null;
}

/** `GET /statistics` (Premium). */
export interface Statistics {
  range: StatsRange;
  today: string;
  window: DateWindow;
  previous_window: DateWindow;
  routine_completion: RateStat;
  previous_routine_completion: RateStat;
  tasks_completed: number;
  previous_tasks_completed: number;
  current_streak: StreakStat;
  longest_streak: StreakStat;
  month: DateWindow;
  heatmap: { date: string; level: number | null; completed: number; expected: number }[];
  trend: {
    window: DateWindow;
    routine_completion: RateStat;
    tasks_completed: number;
    partial: boolean;
  }[];
  routines: {
    id: string;
    name: string;
    archived: boolean;
    completion: RateStat;
    activities: ActivityStats[];
  }[];
}
