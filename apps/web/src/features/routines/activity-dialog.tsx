"use client";

import { useState } from "react";

import { ACTIVITY_ICONS, ActivityIcon } from "@/components/pulse/activity-icon";
import { inputClass, selectClass } from "@/components/pulse/form-field";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useDemoStore } from "@/features/demo/store";
import { type Activity, type Recurrence, WEEKDAYS } from "@/features/demo/types";
import { cn } from "@/lib/utils";

type RecurrenceType = Recurrence["type"];

const RECURRENCE_OPTIONS: { value: RecurrenceType; label: string }[] = [
  { value: "daily", label: "Daily" },
  { value: "weekdays", label: "Selected weekdays" },
  { value: "weekly_target", label: "Flexible weekly frequency" },
  { value: "weekly", label: "Weekly" },
  { value: "monthly", label: "Monthly" },
];

function initialRecurrence(type: RecurrenceType, existing?: Recurrence): Recurrence {
  if (existing?.type === type) return existing;
  switch (type) {
    case "daily":
      return { type };
    case "weekdays":
      return { type, days: [0, 2, 4] };
    case "weekly_target":
      return { type, timesPerWeek: 3 };
    case "weekly":
      return { type, day: 0 };
    case "monthly":
      return { type, dayOfMonth: 1 };
  }
}

/** "Configure activity" modal from the Stitch routines screen (create + edit). */
export function ActivityDialog({
  open,
  onOpenChange,
  activity,
  defaultRoutineId,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  activity?: Activity;
  defaultRoutineId?: string;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent>
        {/* Keyed so each opening starts from the activity's current values. */}
        {open && (
          <ActivityForm
            key={activity?.id ?? "new"}
            activity={activity}
            defaultRoutineId={defaultRoutineId}
            onDone={() => onOpenChange(false)}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}

function ActivityForm({
  activity,
  defaultRoutineId,
  onDone,
}: {
  activity?: Activity;
  defaultRoutineId?: string;
  onDone: () => void;
}) {
  const store = useDemoStore();
  const [name, setName] = useState(activity?.name ?? "");
  const [routineId, setRoutineId] = useState(
    activity?.routineId ?? defaultRoutineId ?? store.routines[0]?.id ?? "",
  );
  const [icon, setIcon] = useState(activity?.icon ?? "book-open");
  const [recurrence, setRecurrence] = useState<Recurrence>(
    activity?.recurrence ?? { type: "daily" },
  );
  const [active, setActive] = useState(activity?.active ?? true);
  const [error, setError] = useState<string>();

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    if (!name.trim()) return setError("Give the activity a name.");
    if (recurrence.type === "weekdays" && recurrence.days.length === 0) {
      return setError("Pick at least one weekday.");
    }
    const values = { name: name.trim(), routineId, icon, recurrence, active };
    if (activity) store.updateActivity(activity.id, values);
    else store.addActivity(values);
    onDone();
  };

  return (
    <form onSubmit={submit} className="flex flex-col">
      <DialogHeader>
        <DialogTitle>{activity ? "Edit activity" : "Configure activity"}</DialogTitle>
        <DialogDescription>
          Choose when this activity should appear on your Today page.
        </DialogDescription>
      </DialogHeader>
      <div className="flex flex-col gap-4 py-4">
        <label className="flex flex-col gap-1 text-label-lg text-on-surface">
          Activity name
          <input
            value={name}
            onChange={(e) => {
              setName(e.target.value);
              setError(undefined);
            }}
            placeholder="e.g. Read 10 pages"
            maxLength={100}
            aria-invalid={error && !name.trim() ? true : undefined}
            className={inputClass}
            autoFocus
          />
        </label>

        <fieldset className="flex flex-col gap-1">
          <legend className="mb-1 text-label-lg text-on-surface">Icon</legend>
          <div className="flex flex-wrap gap-1">
            {Object.keys(ACTIVITY_ICONS).map((key) => (
              <button
                key={key}
                type="button"
                aria-label={key.replace("-", " ")}
                aria-pressed={icon === key}
                onClick={() => setIcon(key)}
                className={cn(
                  "flex size-8 items-center justify-center rounded border transition-colors",
                  icon === key
                    ? "border-primary bg-secondary-container text-on-secondary-container"
                    : "border-hairline text-on-surface-variant hover:bg-surface-container-low",
                )}
              >
                <ActivityIcon name={key} className="size-4" />
              </button>
            ))}
          </div>
        </fieldset>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <label className="flex flex-col gap-1 text-label-lg text-on-surface">
            Routine
            <select
              aria-label="Routine"
              value={routineId}
              onChange={(e) => setRoutineId(e.target.value)}
              className={selectClass}
            >
              {store.routines.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-label-lg text-on-surface">
            Recurrence
            <select
              aria-label="Recurrence"
              value={recurrence.type}
              onChange={(e) =>
                setRecurrence(
                  initialRecurrence(e.target.value as RecurrenceType, activity?.recurrence),
                )
              }
              className={selectClass}
            >
              {RECURRENCE_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
          </label>
        </div>

        <RecurrenceDetails recurrence={recurrence} onChange={setRecurrence} />

        <label className="flex items-center gap-2 text-body-md text-on-surface">
          <input
            type="checkbox"
            checked={active}
            onChange={(e) => setActive(e.target.checked)}
            className="size-4 rounded-sm accent-primary"
          />
          Active immediately
        </label>

        {error && (
          <p role="alert" className="text-body-sm text-error">
            {error}
          </p>
        )}
      </div>
      <DialogFooter>
        <DialogClose asChild>
          <Button type="button" variant="secondary" size="lg">
            Cancel
          </Button>
        </DialogClose>
        <Button type="submit" size="lg">
          Save activity
        </Button>
      </DialogFooter>
    </form>
  );
}

function RecurrenceDetails({
  recurrence,
  onChange,
}: {
  recurrence: Recurrence;
  onChange: (r: Recurrence) => void;
}) {
  const box = "rounded border border-hairline bg-surface-container-low p-3";
  switch (recurrence.type) {
    case "weekly_target":
      return (
        <div className={cn(box, "flex items-center justify-between gap-3")}>
          <span className="flex flex-col">
            <span className="text-label-lg text-on-surface">Weekly target</span>
            <span className="text-body-sm text-on-surface-variant">
              Any days of the week count.
            </span>
          </span>
          <select
            aria-label="Times per week"
            value={recurrence.timesPerWeek}
            onChange={(e) => onChange({ ...recurrence, timesPerWeek: Number(e.target.value) })}
            className={cn(selectClass, "w-auto")}
          >
            {[1, 2, 3, 4, 5, 6].map((n) => (
              <option key={n} value={n}>
                {n} {n === 1 ? "time" : "times"} / week
              </option>
            ))}
          </select>
        </div>
      );
    case "weekdays":
      return (
        <fieldset className={cn(box, "flex flex-col gap-2")}>
          <legend className="sr-only">Weekdays</legend>
          <span className="text-label-lg text-on-surface">Repeat on</span>
          <div className="flex flex-wrap gap-1">
            {WEEKDAYS.map((day, index) => {
              const on = recurrence.days.includes(index);
              return (
                <button
                  key={day}
                  type="button"
                  aria-pressed={on}
                  aria-label={day}
                  onClick={() =>
                    onChange({
                      ...recurrence,
                      days: on
                        ? recurrence.days.filter((d) => d !== index)
                        : [...recurrence.days, index].sort(),
                    })
                  }
                  className={cn(
                    "h-8 w-10 rounded border text-label-sm transition-colors",
                    on
                      ? "border-primary bg-primary text-on-primary"
                      : "border-hairline bg-card text-on-surface-variant hover:text-on-surface",
                  )}
                >
                  {day.slice(0, 3)}
                </button>
              );
            })}
          </div>
        </fieldset>
      );
    case "weekly":
      return (
        <label
          className={cn(
            box,
            "flex items-center justify-between gap-3 text-label-lg text-on-surface",
          )}
        >
          Day of the week
          <select
            aria-label="Day of the week"
            value={recurrence.day}
            onChange={(e) => onChange({ ...recurrence, day: Number(e.target.value) })}
            className={cn(selectClass, "w-auto")}
          >
            {WEEKDAYS.map((day, index) => (
              <option key={day} value={index}>
                {day}
              </option>
            ))}
          </select>
        </label>
      );
    case "monthly":
      return (
        <label
          className={cn(
            box,
            "flex items-center justify-between gap-3 text-label-lg text-on-surface",
          )}
        >
          <span className="flex flex-col">
            Day of the month
            <span className="text-body-sm font-normal text-on-surface-variant">
              Shorter months use their last day.
            </span>
          </span>
          <select
            aria-label="Day of the month"
            value={recurrence.dayOfMonth}
            onChange={(e) => onChange({ ...recurrence, dayOfMonth: Number(e.target.value) })}
            className={cn(selectClass, "w-auto")}
          >
            {Array.from({ length: 31 }, (_, i) => i + 1).map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </label>
      );
    default:
      return null;
  }
}
