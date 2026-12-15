"use client";

import { useState } from "react";

import { inputClass } from "@/components/pulse/form-field";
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
import type { Routine } from "@/features/demo/types";

export function RenameRoutineDialog({
  routine,
  onClose,
}: {
  routine?: Routine;
  onClose: () => void;
}) {
  return (
    <Dialog open={!!routine} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-md">
        {routine && <RenameForm key={routine.id} routine={routine} onDone={onClose} />}
      </DialogContent>
    </Dialog>
  );
}

function RenameForm({ routine, onDone }: { routine: Routine; onDone: () => void }) {
  const store = useDemoStore();
  const [name, setName] = useState(routine.name);
  const [description, setDescription] = useState(routine.description ?? "");
  return (
    <form
      className="flex flex-col"
      onSubmit={(event) => {
        event.preventDefault();
        if (!name.trim()) return;
        store.renameRoutine(routine.id, name.trim(), description.trim() || undefined);
        onDone();
      }}
    >
      <DialogHeader>
        <DialogTitle>Edit routine</DialogTitle>
        <DialogDescription>The name and label shown above its activities.</DialogDescription>
      </DialogHeader>
      <div className="flex flex-col gap-4 py-4">
        <label className="flex flex-col gap-1 text-label-lg text-on-surface">
          Name
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            maxLength={100}
            className={inputClass}
            autoFocus
          />
        </label>
        <label className="flex flex-col gap-1 text-label-lg text-on-surface">
          Label <span className="font-normal text-on-surface-variant">(optional)</span>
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
        <Button type="submit" size="lg" disabled={!name.trim()}>
          Save
        </Button>
      </DialogFooter>
    </form>
  );
}
