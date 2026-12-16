"use client";

import { useState } from "react";
import { toast } from "sonner";

import { ACTIVITY_ICONS, ActivityIcon } from "@/components/pulse/activity-icon";
import { FormError, inputClass, selectClass } from "@/components/pulse/form-field";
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
import { ApiError, fieldErrors } from "@/lib/api/client";
import type { Activity, IsoWeekday, Recurrence, RecurrenceType, Routine } from "@/lib/api/types";
import { defaultRecurrence, ISO_WEEKDAYS, RECURRENCE_OPTIONS } from "@/lib/recurrence";
import { cn } from "@/lib/utils";

import { useActivityActions } from "./api";

/** "Configure activity" modal from the Stitch routines screen (create + edit). */
export function ActivityDialog({
  open,
  onOpenChange,
  activity,
  routines,
  defaultRoutineId,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  activity?: Activity;
  /** Routines the activity can belong to (active ones). */
  routines: Routine[];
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
            routines={routines}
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
  routines,
  defaultRoutineId,
  onDone,
}: {
  activity?: Activity;
  routines: Routine[];
  defaultRoutineId?: string;
  onDone: () => void;
}) {
  const actions = useActivityActions();
  const mutation = activity ? actions.update : actions.create;
  const [name, setName] = useState(activity?.name ?? "");
  const [routineId, setRoutineId] = useState(
    activity?.routine_id ?? defaultRoutineId ?? routines[0]?.id ?? "",
  );
  const [icon, setIcon] = useState<string | null>(activity?.icon ?? "book-open");
  const [recurrence, setRecurrence] = useState<Recurrence>(
    activity?.recurrence ?? { type: "daily" },
  );
  const [active, setActive] = useState(activity?.is_active ?? true);
  const [error, setError] = useState<string>();
  const serverFields = fieldErrors(mutation.error);

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    if (!name.trim()) return setError("Give the activity a name.");
    if (recurrence.type === "weekdays" && recurrence.weekdays.length === 0) {
      return setError("Pick at least one weekday.");
    }
    if (!routineId) return setError("Create a routine first.");
    setError(undefined);
    const values = { name: name.trim(), icon, recurrence, is_active: active };
    const onSuccess = () => {
      toast.success(activity ? "Activity saved" : `Added “${values.name}”`);
      onDone();
    };
    if (activity) {
      actions.update.mutate(
        {
          id: activity.id,
          ...values,
          ...(routineId !== activity.routine_id ? { routine_id: routineId } : {}),
        },
        { onSuccess },
      );
    } else {
      actions.create.mutate({ routine_id: routineId, ...values }, { onSuccess });
    }
  };

  const serverError =
    mutation.error instanceof ApiError && mutation.error.code !== "validation_error"
      ? mutation.error.message
      : Object.keys(serverFields).length
        ? "Some details are invalid. Please check them."
        : undefined;

  return (
    <form onSubmit={submit} className="flex flex-col">
      <DialogHeader>
        <DialogTitle>{activity ? "Edit activity" : "Configure activity"}</DialogTitle>
        <DialogDescription>
          Choose when this activity should appear on your Today page.
        </DialogDescription>
      </DialogHeader>
      <div className="flex flex-col gap-4 py-4">
        <FormError>{serverError}</FormError>
        <label className="flex flex-col gap-1 text-label-lg text-on-surface">
          Activity name
          <input
            value={name}
            onChange={(e) => {
              setName(e.target.value);
              setError(undefined);
            }}
            placeholder="e.g. Read 10 pages"
            maxLength={200}
            aria-invalid={(error && !name.trim()) || serverFields.name ? true : undefined}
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
              {routines.map((r) => (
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
              onChange={(e) => {
                const type = e.target.value as RecurrenceType;
                setRecurrence(
                  activity?.recurrence.type === type
                    ? activity.recurrence
                    : defaultRecurrence(type),
                );
              }}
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
          {activity ? "Active (unchecked = paused)" : "Active immediately"}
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
        <Button type="submit" size="lg" disabled={mutation.isPending}>
          {mutation.isPending ? "Saving…" : "Save activity"}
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
  const hint = RECURRENCE_OPTIONS.find((o) => o.value === recurrence.type)?.hint;
  switch (recurrence.type) {
    case "times_per_week":
      return (
        <div className={cn(box, "flex items-center justify-between gap-3")}>
          <span className="flex flex-col">
            <span className="text-label-lg text-on-surface">Weekly target</span>
            <span className="text-body-sm text-on-surface-variant">{hint}</span>
          </span>
          <select
            aria-label="Times per week"
            value={recurrence.target_count}
            onChange={(e) => onChange({ ...recurrence, target_count: Number(e.target.value) })}
            className={cn(selectClass, "w-auto")}
          >
            {[1, 2, 3, 4, 5, 6, 7].map((n) => (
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
            {ISO_WEEKDAYS.map((day) => {
              const on = recurrence.weekdays.includes(day.value);
              return (
                <button
                  key={day.value}
                  type="button"
                  aria-pressed={on}
                  aria-label={day.long}
                  onClick={() =>
                    onChange({
                      ...recurrence,
                      weekdays: on
                        ? recurrence.weekdays.filter((d) => d !== day.value)
                        : ([...recurrence.weekdays, day.value].sort() as IsoWeekday[]),
                    })
                  }
                  className={cn(
                    "h-8 w-11 rounded border text-label-sm transition-colors",
                    on
                      ? "border-primary bg-primary text-on-primary"
                      : "border-hairline bg-card text-on-surface-variant hover:text-on-surface",
                  )}
                >
                  {day.short}
                </button>
              );
            })}
          </div>
        </fieldset>
      );
    default:
      return hint ? <p className="-mt-2 text-body-sm text-on-surface-variant">{hint}</p> : null;
  }
}
