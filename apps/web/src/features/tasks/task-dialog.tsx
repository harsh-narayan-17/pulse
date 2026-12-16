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
import type { Task, TaskInput } from "@/lib/api/types";

import { useTaskActions } from "./api";
import { placementOf, samePlacement, ScheduleFields, scheduleOf } from "./schedule-fields";

/** Edit a task's title, notes, schedule and priority. Only changed fields are sent. */
export function TaskDialog({ task, onClose }: { task?: Task; onClose: () => void }) {
  return (
    <Dialog open={!!task} onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        {task && <TaskForm key={task.id} task={task} onDone={onClose} />}
      </DialogContent>
    </Dialog>
  );
}

function TaskForm({ task, onDone }: { task: Task; onDone: () => void }) {
  const { update } = useTaskActions();
  const initial = scheduleOf(task);
  const [title, setTitle] = useState(task.title);
  const [description, setDescription] = useState(task.description ?? "");
  const [schedule, setSchedule] = useState(initial);

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    if (!title.trim()) return;
    const body: TaskInput = {};
    if (title.trim() !== task.title) body.title = title.trim();
    if ((description.trim() || null) !== task.description)
      body.description = description.trim() || null;
    if (schedule.priority !== task.priority) body.priority = schedule.priority;
    if (!samePlacement(schedule, initial)) Object.assign(body, placementOf(schedule));
    if (Object.keys(body).length === 0) return onDone();
    update.mutate(
      { id: task.id, ...body },
      { onSuccess: () => (toast.success("Task saved"), onDone()) },
    );
  };

  return (
    <form onSubmit={submit} className="flex flex-col">
      <DialogHeader>
        <DialogTitle>Edit task</DialogTitle>
        <DialogDescription>
          Changing the date keeps the original in the task&apos;s history.
        </DialogDescription>
      </DialogHeader>
      <div className="flex flex-col gap-4 py-4">
        <FormError>{update.error instanceof ApiError ? update.error.message : undefined}</FormError>
        <label className="flex flex-col gap-1 text-label-lg text-on-surface">
          Title
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            maxLength={500}
            className={inputClass}
            autoFocus
          />
        </label>
        <label className="flex flex-col gap-1 text-label-lg text-on-surface">
          Notes
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            maxLength={5000}
            rows={3}
            className={inputClass}
          />
        </label>
        <ScheduleFields value={schedule} onChange={setSchedule} />
      </div>
      <DialogFooter>
        <DialogClose asChild>
          <Button type="button" variant="secondary" size="lg">
            Cancel
          </Button>
        </DialogClose>
        <Button type="submit" size="lg" disabled={!title.trim() || update.isPending}>
          {update.isPending ? "Saving…" : "Save"}
        </Button>
      </DialogFooter>
    </form>
  );
}
