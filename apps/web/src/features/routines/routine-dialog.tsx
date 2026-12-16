"use client";

import { useState } from "react";
import { toast } from "sonner";

import { FormError, inputClass } from "@/components/pulse/form-field";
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
import { ApiError } from "@/lib/api/client";
import type { Routine } from "@/lib/api/types";

import { useRoutineActions } from "./api";

/** Create a routine, or edit an existing one's name and label. */
export function RoutineDialog({
  open,
  onOpenChange,
  routine,
  onPlanLimit,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  routine?: Routine;
  /** Called when the server says the plan doesn't allow another routine. */
  onPlanLimit: () => void;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-md">
        {open && (
          <RoutineForm
            key={routine?.id ?? "new"}
            routine={routine}
            onDone={() => onOpenChange(false)}
            onPlanLimit={() => {
              onOpenChange(false);
              onPlanLimit();
            }}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}

function RoutineForm({
  routine,
  onDone,
  onPlanLimit,
}: {
  routine?: Routine;
  onDone: () => void;
  onPlanLimit: () => void;
}) {
  const actions = useRoutineActions();
  const mutation = routine ? actions.update : actions.create;
  const [name, setName] = useState(routine?.name ?? "");
  const [description, setDescription] = useState(routine?.description ?? "");

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    if (!name.trim()) return;
    const values = { name: name.trim(), description: description.trim() || null };
    const onError = (error: Error) => {
      if (error instanceof ApiError && error.code === "plan_limit_reached") onPlanLimit();
    };
    if (routine) {
      actions.update.mutate(
        { id: routine.id, ...values },
        { onSuccess: () => (toast.success("Routine saved"), onDone()), onError },
      );
    } else {
      actions.create.mutate(values, {
        onSuccess: () => (toast.success(`Created “${values.name}”`), onDone()),
        onError,
      });
    }
  };

  const serverError =
    mutation.error instanceof ApiError && mutation.error.code !== "plan_limit_reached"
      ? mutation.error.message
      : undefined;

  return (
    <form className="flex flex-col" onSubmit={submit}>
      <DialogHeader>
        <DialogTitle>{routine ? "Edit routine" : "New routine"}</DialogTitle>
        <DialogDescription>
          A routine groups recurring activities, like “Personal Development” or “Fitness”.
        </DialogDescription>
      </DialogHeader>
      <div className="flex flex-col gap-4 py-4">
        <FormError>{serverError}</FormError>
        <label className="flex flex-col gap-1 text-label-lg text-on-surface">
          Name
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={100}
            placeholder="e.g. Personal Development"
            className={inputClass}
            autoFocus
          />
        </label>
        <label className="flex flex-col gap-1 text-label-lg text-on-surface">
          <span>
            Label <span className="font-normal text-on-surface-variant">(optional)</span>
          </span>
          <input
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            maxLength={40}
            placeholder="e.g. Growth"
            className={inputClass}
          />
        </label>
      </div>
      <DialogFooter>
        <DialogClose asChild>
          <Button type="button" variant="secondary" size="lg">
            Cancel
          </Button>
        </DialogClose>
        <Button type="submit" size="lg" disabled={!name.trim() || mutation.isPending}>
          {mutation.isPending ? "Saving…" : routine ? "Save" : "Create routine"}
        </Button>
      </DialogFooter>
    </form>
  );
}
