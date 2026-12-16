"use client";

import { selectClass } from "@/components/pulse/form-field";
import type { Task, TaskInput, TaskPriority } from "@/lib/api/types";
import { formatDateOnly } from "@/lib/dates";
import { cn } from "@/lib/utils";

/** How the user places a task. "today"/"tomorrow" become real dates on the server. */
export type ScheduleMode = "today" | "tomorrow" | "someday" | "date";

export interface ScheduleValue {
  mode: ScheduleMode;
  date: string; // YYYY-MM-DD, used when mode === "date"
  time: string; // "HH:MM" or ""
  priority: TaskPriority;
}

export const EMPTY_SCHEDULE: ScheduleValue = {
  mode: "today",
  date: "",
  time: "",
  priority: "normal",
};

export function scheduleOf(task: Task): ScheduleValue {
  const undated = task.manual_bucket;
  return {
    mode: task.due_date ? "date" : (undated ?? "someday"),
    date: task.due_date ?? "",
    time: task.due_time ?? "",
    priority: task.priority,
  };
}

/** The placement part of a create/update body for a schedule value. */
export function placementOf(value: ScheduleValue): TaskInput {
  const time = value.mode !== "someday" && value.time ? value.time : null;
  if (value.mode === "date") return { due_date: value.date || null, due_time: time };
  if (value.mode === "someday") return { schedule: "someday" };
  // An undated Today/Tomorrow task created through the API stays undated if untouched;
  // choosing Today/Tomorrow here gives it that date.
  return { schedule: value.mode, due_time: time };
}

export function samePlacement(a: ScheduleValue, b: ScheduleValue): boolean {
  return a.mode === b.mode && a.date === b.date && a.time === b.time;
}

const fieldClass = cn(selectClass, "py-1 text-body-sm");

export function ScheduleFields({
  value,
  onChange,
  className,
}: {
  value: ScheduleValue;
  onChange: (value: ScheduleValue) => void;
  className?: string;
}) {
  const set = (patch: Partial<ScheduleValue>) => onChange({ ...value, ...patch });
  return (
    <div className={cn("grid grid-cols-2 gap-2 sm:grid-cols-4", className)}>
      <select
        aria-label="Schedule"
        value={value.mode}
        onChange={(e) => set({ mode: e.target.value as ScheduleMode })}
        className={fieldClass}
      >
        <option value="today">Today</option>
        <option value="tomorrow">Tomorrow</option>
        <option value="someday">Someday (no date)</option>
        <option value="date">
          {value.mode === "date" && value.date ? formatDateOnly(value.date) : "Pick a date…"}
        </option>
      </select>
      {value.mode === "date" ? (
        <input
          type="date"
          aria-label="Due date"
          value={value.date}
          required
          onChange={(e) => set({ date: e.target.value })}
          className={cn(fieldClass, "font-mono text-mono-sm")}
        />
      ) : null}
      <input
        type="time"
        aria-label="Optional time"
        value={value.mode === "someday" ? "" : value.time}
        disabled={value.mode === "someday"}
        onChange={(e) => set({ time: e.target.value })}
        className={cn(fieldClass, "font-mono text-mono-sm disabled:opacity-50")}
      />
      <select
        aria-label="Priority"
        value={value.priority}
        onChange={(e) => set({ priority: e.target.value as TaskPriority })}
        className={fieldClass}
      >
        <option value="normal">Priority: Normal</option>
        <option value="high">Priority: High</option>
        <option value="low">Priority: Low</option>
      </select>
    </div>
  );
}
