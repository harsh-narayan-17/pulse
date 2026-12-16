"use client";

import { Archive, Pencil, Plus, Repeat } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { MobileFab, PageContainer } from "@/components/layout/app-shell";
import { ActivityIcon } from "@/components/pulse/activity-icon";
import { PageHeader } from "@/components/pulse/page-header";
import { ListPanel } from "@/components/pulse/panel";
import { Pill } from "@/components/pulse/pill";
import { ProgressBar } from "@/components/pulse/progress-bar";
import { EmptyState } from "@/components/pulse/states";
import { UpgradeDialog } from "@/components/pulse/upgrade-dialog";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { useDemoStore } from "@/features/demo/store";
import { type Activity, describeRecurrence, type Routine } from "@/features/demo/types";
import { cn } from "@/lib/utils";

import { ActivityDialog } from "./activity-dialog";
import { RenameRoutineDialog } from "./rename-routine-dialog";

export function RoutinesView() {
  const store = useDemoStore();
  const [upgradeOpen, setUpgradeOpen] = useState(false);
  const [editor, setEditor] = useState<{
    open: boolean;
    activity?: Activity;
    routineId?: string;
  }>({ open: false });
  const [archiving, setArchiving] = useState<Activity>();
  const [renaming, setRenaming] = useState<Routine>();

  const openNew = (routineId?: string) => setEditor({ open: true, routineId });

  return (
    <PageContainer width="4xl">
      <PageHeader
        title="Routines"
        description="Manage recurring activities and when they appear on Today."
        actions={
          <Button size="lg" onClick={() => setUpgradeOpen(true)}>
            <Plus /> New routine
          </Button>
        }
      />

      {store.routines.map((routine) => {
        const activities = store.activities.filter((a) => a.routineId === routine.id);
        return (
          <section
            key={routine.id}
            aria-labelledby={`routine-${routine.id}`}
            className="flex flex-col gap-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <h2 id={`routine-${routine.id}`} className="text-headline-md text-on-surface">
                  {routine.name}
                </h2>
                {routine.description && <Pill>{routine.description}</Pill>}
                <span className="font-mono text-mono-sm text-on-surface-variant">
                  {activities.length} {activities.length === 1 ? "activity" : "activities"}
                </span>
              </div>
              <div className="flex items-center gap-1">
                <Button variant="secondary" size="sm" onClick={() => openNew(routine.id)}>
                  <Plus /> Add activity
                </Button>
                <RowIconButton
                  label={`Rename ${routine.name}`}
                  onClick={() => setRenaming(routine)}
                >
                  <Pencil />
                </RowIconButton>
              </div>
            </div>

            {activities.length === 0 ? (
              <EmptyState
                icon={<Repeat />}
                title="No activities yet"
                description="Activities are the habits in this routine, like reading or a workout."
                action={
                  <Button size="sm" onClick={() => openNew(routine.id)}>
                    <Plus /> Add activity
                  </Button>
                }
              />
            ) : (
              <ListPanel>
                {activities.map((activity) => (
                  <ActivityRow
                    key={activity.id}
                    activity={activity}
                    onEdit={() => setEditor({ open: true, activity })}
                    onArchive={() => setArchiving(activity)}
                  />
                ))}
              </ListPanel>
            )}
          </section>
        );
      })}

      <ActivityDialog
        open={editor.open}
        onOpenChange={(open) => setEditor((s) => ({ ...s, open }))}
        activity={editor.activity}
        defaultRoutineId={editor.routineId}
      />

      <AlertDialog open={!!archiving} onOpenChange={(open) => !open && setArchiving(undefined)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Archive “{archiving?.name}”?</AlertDialogTitle>
            <AlertDialogDescription>
              It stops appearing on Today. Its history stays in your statistics.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction
              onClick={() => {
                if (!archiving) return;
                store.archiveActivity(archiving.id);
                toast(`Archived “${archiving.name}”`);
              }}
            >
              Archive
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <RenameRoutineDialog routine={renaming} onClose={() => setRenaming(undefined)} />

      <UpgradeDialog
        open={upgradeOpen}
        onOpenChange={setUpgradeOpen}
        title="Create multiple routines"
        description="Free includes one routine. Premium lets you split morning, work, fitness, and weekend routines into separate plans."
        benefits={["Multiple routines", "Full statistics history", "Advanced routine analytics"]}
        dismissLabel="Stay on Free"
      />

      <MobileFab label="Add activity" onClick={() => openNew()} icon={<Plus />} />
    </PageContainer>
  );
}

function ActivityRow({
  activity,
  onEdit,
  onArchive,
}: {
  activity: Activity;
  onEdit: () => void;
  onArchive: () => void;
}) {
  const { recurrence } = activity;
  const weekly = recurrence.type === "weekly_target";
  return (
    <li className="flex items-center gap-3 px-4 py-3">
      <span
        className={cn(
          "flex size-9 shrink-0 items-center justify-center rounded bg-surface-container-low",
          activity.active ? "text-primary" : "text-on-surface-variant",
        )}
      >
        <ActivityIcon name={activity.icon} className="size-[18px]" />
      </span>
      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="flex min-w-0 items-baseline gap-2">
          <span className="truncate text-body-md text-on-surface">{activity.name}</span>
          {weekly && (
            <span className="shrink-0 text-body-sm text-on-surface-variant">
              · {describeRecurrence(recurrence)}
            </span>
          )}
        </span>
        {weekly ? (
          <span className="flex items-center gap-2">
            <ProgressBar
              value={((activity.weekCompleted ?? 0) / recurrence.timesPerWeek) * 100}
              className="h-1 w-24"
            />
            <span className="font-mono text-mono-sm text-on-surface-variant">
              {activity.weekCompleted ?? 0}/{recurrence.timesPerWeek} completed this week
            </span>
          </span>
        ) : (
          <span className="text-body-sm text-on-surface-variant">
            {describeRecurrence(recurrence)}
          </span>
        )}
      </span>
      <Pill tone={activity.active ? "accent" : "neutral"} className="hidden sm:inline-flex">
        {activity.active ? "Active" : "Paused"}
      </Pill>
      <span className="flex items-center">
        <RowIconButton label={`Edit ${activity.name}`} onClick={onEdit}>
          <Pencil />
        </RowIconButton>
        <RowIconButton label={`Archive ${activity.name}`} onClick={onArchive}>
          <Archive />
        </RowIconButton>
      </span>
    </li>
  );
}

function RowIconButton({
  label,
  onClick,
  children,
}: {
  label: string;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      onClick={onClick}
      className="rounded p-1.5 text-on-surface-variant transition-colors hover:bg-surface-container hover:text-on-surface [&_svg]:size-4"
    >
      {children}
    </button>
  );
}
