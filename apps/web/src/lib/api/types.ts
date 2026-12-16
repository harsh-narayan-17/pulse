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
