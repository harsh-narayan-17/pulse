"use client";

import {
  Archive,
  ArchiveRestore,
  ArrowDown,
  ArrowUp,
  Ellipsis,
  Pause,
  Pencil,
  Play,
  Plus,
  Repeat,
  Trash2,
} from "lucide-react";
import { type ReactNode, useState } from "react";
import { toast } from "sonner";

import { MobileFab, PageContainer } from "@/components/layout/app-shell";
import { ActivityIcon } from "@/components/pulse/activity-icon";
import { PageHeader } from "@/components/pulse/page-header";
import { ListPanel } from "@/components/pulse/panel";
import { Pill } from "@/components/pulse/pill";
import { EmptyState, ErrorState, ListSkeleton } from "@/components/pulse/states";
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
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { ApiError } from "@/lib/api/client";
import type { Activity, Routine } from "@/lib/api/types";
import { describeRecurrence } from "@/lib/recurrence";
import { cn } from "@/lib/utils";

import { ActivityDialog } from "./activity-dialog";
import { useActivityActions, useEntitlements, useRoutineActions, useRoutines } from "./api";
import { RoutineDialog } from "./routine-dialog";

type Confirm =
  | { kind: "archive-routine"; routine: Routine }
  | { kind: "delete-routine"; routine: Routine }
  | { kind: "archive-activity"; activity: Activity }
  | { kind: "delete-activity"; activity: Activity };

function errorToast(error: unknown) {
  toast.error(
    error instanceof ApiError ? error.message : "Something went wrong. Please try again.",
  );
}

/** Move `id` one place up or down within `ids`. */
function moved(ids: string[], id: string, direction: -1 | 1): string[] {
  const index = ids.indexOf(id);
  const target = index + direction;
  if (index < 0 || target < 0 || target >= ids.length) return ids;
  const next = [...ids];
  [next[index], next[target]] = [next[target]!, next[index]!];
  return next;
}

export function RoutinesView() {
  const [showArchived, setShowArchived] = useState(false);
  const routinesQuery = useRoutines(showArchived);
  const entitlements = useEntitlements();
  const routineActions = useRoutineActions();
  const activityActions = useActivityActions();

  const [upgradeOpen, setUpgradeOpen] = useState(false);
  const [routineDialog, setRoutineDialog] = useState<{ open: boolean; routine?: Routine }>({
    open: false,
  });
  const [editor, setEditor] = useState<{ open: boolean; activity?: Activity; routineId?: string }>({
    open: false,
  });
  const [confirm, setConfirm] = useState<Confirm>();

  const routines = routinesQuery.data ?? [];
  const activeRoutines = routines.filter((r) => !r.archived_at);
  const activeIds = activeRoutines.map((r) => r.id);

  const newRoutine = () => {
    if (entitlements.data && !entitlements.data.can_create_routine) setUpgradeOpen(true);
    else setRoutineDialog({ open: true });
  };
  const newActivity = (routineId?: string) => {
    if (activeRoutines.length === 0) return newRoutine();
    setEditor({ open: true, routineId });
  };

  const runConfirm = () => {
    if (!confirm) return;
    switch (confirm.kind) {
      case "archive-routine":
        return routineActions.archive.mutate(confirm.routine.id, {
          onSuccess: () => toast(`Archived “${confirm.routine.name}”`),
          onError: errorToast,
        });
      case "delete-routine":
        return routineActions.remove.mutate(confirm.routine.id, {
          onSuccess: () => toast(`Deleted “${confirm.routine.name}”`),
          onError: errorToast,
        });
      case "archive-activity":
        return activityActions.archive.mutate(confirm.activity.id, {
          onSuccess: () => toast(`Archived “${confirm.activity.name}”`),
          onError: errorToast,
        });
      case "delete-activity":
        return activityActions.remove.mutate(confirm.activity.id, {
          onSuccess: () => toast(`Deleted “${confirm.activity.name}”`),
          onError: errorToast,
        });
    }
  };

  return (
    <PageContainer width="4xl">
      <PageHeader
        title="Routines"
        description="Collections of recurring activities with independent schedules."
        actions={
          <>
            <Button
              variant="ghost"
              size="lg"
              aria-pressed={showArchived}
              onClick={() => setShowArchived((v) => !v)}
            >
              <Archive /> {showArchived ? "Hide archived" : "Show archived"}
            </Button>
            <Button size="lg" onClick={newRoutine}>
              <Plus /> New routine
            </Button>
          </>
        }
      />

      {routinesQuery.isPending ? (
        <ListSkeleton rows={4} />
      ) : routinesQuery.isError ? (
        <ErrorState onRetry={() => routinesQuery.refetch()} />
      ) : routines.length === 0 ? (
        <EmptyState
          icon={<Repeat />}
          title="Create your first routine"
          description="A routine groups recurring activities, like reading, journaling or a workout. Its activities show up on Today on the days they're scheduled."
          action={
            <Button onClick={newRoutine}>
              <Plus /> New routine
            </Button>
          }
        />
      ) : (
        routines.map((routine) => (
          <RoutineSection
            key={routine.id}
            routine={routine}
            canMoveUp={!routine.archived_at && activeIds.indexOf(routine.id) > 0}
            canMoveDown={
              !routine.archived_at && activeIds.indexOf(routine.id) < activeIds.length - 1
            }
            onMove={(direction) =>
              routineActions.reorder.mutate(moved(activeIds, routine.id, direction), {
                onError: errorToast,
              })
            }
            onEdit={() => setRoutineDialog({ open: true, routine })}
            onAddActivity={() => newActivity(routine.id)}
            onArchive={() => setConfirm({ kind: "archive-routine", routine })}
            onRestore={() =>
              routineActions.restore.mutate(routine.id, {
                onSuccess: () => toast(`Restored “${routine.name}”`),
                onError: (error) =>
                  error instanceof ApiError && error.code === "plan_limit_reached"
                    ? setUpgradeOpen(true)
                    : errorToast(error),
              })
            }
            onDelete={() => setConfirm({ kind: "delete-routine", routine })}
            onEditActivity={(activity) => setEditor({ open: true, activity })}
            onArchiveActivity={(activity) => setConfirm({ kind: "archive-activity", activity })}
            onDeleteActivity={(activity) => setConfirm({ kind: "delete-activity", activity })}
          />
        ))
      )}

      <RoutineDialog
        open={routineDialog.open}
        onOpenChange={(open) => setRoutineDialog((s) => ({ ...s, open }))}
        routine={routineDialog.routine}
        onPlanLimit={() => setUpgradeOpen(true)}
      />

      <ActivityDialog
        open={editor.open}
        onOpenChange={(open) => setEditor((s) => ({ ...s, open }))}
        activity={editor.activity}
        routines={activeRoutines}
        defaultRoutineId={editor.routineId}
      />

      <ConfirmDialog
        confirm={confirm}
        onClose={() => setConfirm(undefined)}
        onConfirm={runConfirm}
      />

      <UpgradeDialog
        open={upgradeOpen}
        onOpenChange={setUpgradeOpen}
        title="Create multiple routines"
        description="The Free plan includes one active routine with unlimited activities. Premium lets you split morning, work, fitness and weekend routines into separate plans. You can also archive a routine to start a new one."
        benefits={["Multiple routines", "Routine-specific statistics", "Historical analytics"]}
        dismissLabel="Stay on Free"
      />

      <MobileFab label="Add activity" onClick={() => newActivity()} icon={<Plus />} />
    </PageContainer>
  );
}

function RoutineSection({
  routine,
  canMoveUp,
  canMoveDown,
  onMove,
  onEdit,
  onAddActivity,
  onArchive,
  onRestore,
  onDelete,
  onEditActivity,
  onArchiveActivity,
  onDeleteActivity,
}: {
  routine: Routine;
  canMoveUp: boolean;
  canMoveDown: boolean;
  onMove: (direction: -1 | 1) => void;
  onEdit: () => void;
  onAddActivity: () => void;
  onArchive: () => void;
  onRestore: () => void;
  onDelete: () => void;
  onEditActivity: (activity: Activity) => void;
  onArchiveActivity: (activity: Activity) => void;
  onDeleteActivity: (activity: Activity) => void;
}) {
  const activityActions = useActivityActions();
  const archived = !!routine.archived_at;
  const currentIds = routine.activities.filter((a) => !a.archived_at).map((a) => a.id);
  const count = currentIds.length;

  return (
    <section
      aria-labelledby={`routine-${routine.id}`}
      className={cn("flex flex-col gap-3", archived && "opacity-75")}
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <h2 id={`routine-${routine.id}`} className="text-headline-md text-on-surface">
            {routine.name}
          </h2>
          {routine.description && <Pill className="max-w-48 truncate">{routine.description}</Pill>}
          {archived && <Pill tone="warning">Archived</Pill>}
          <span className="font-mono text-mono-sm text-on-surface-variant">
            {count} {count === 1 ? "activity" : "activities"}
          </span>
        </div>
        <div className="flex items-center gap-1">
          {archived ? (
            <Button variant="secondary" size="sm" onClick={onRestore}>
              <ArchiveRestore /> Restore
            </Button>
          ) : (
            <>
              <Button variant="secondary" size="sm" onClick={onAddActivity}>
                <Plus /> Add activity
              </Button>
              <RowIconButton label={`Edit ${routine.name}`} onClick={onEdit}>
                <Pencil />
              </RowIconButton>
              <RowIconButton label={`Archive ${routine.name}`} onClick={onArchive}>
                <Archive />
              </RowIconButton>
            </>
          )}
          <MoreMenu label={`More actions for ${routine.name}`}>
            {!archived && (
              <>
                <DropdownMenuItem disabled={!canMoveUp} onSelect={() => onMove(-1)}>
                  <ArrowUp /> Move up
                </DropdownMenuItem>
                <DropdownMenuItem disabled={!canMoveDown} onSelect={() => onMove(1)}>
                  <ArrowDown /> Move down
                </DropdownMenuItem>
                <DropdownMenuSeparator />
              </>
            )}
            <DropdownMenuItem variant="destructive" onSelect={onDelete}>
              <Trash2 /> Delete routine
            </DropdownMenuItem>
          </MoreMenu>
        </div>
      </div>

      {routine.activities.length === 0 ? (
        <EmptyState
          icon={<Repeat />}
          title="No activities yet"
          description="Activities are the habits in this routine, like reading or a workout."
          action={
            !archived && (
              <Button size="sm" onClick={onAddActivity}>
                <Plus /> Add activity
              </Button>
            )
          }
        />
      ) : (
        <ListPanel>
          {routine.activities.map((activity) => {
            const index = currentIds.indexOf(activity.id);
            return (
              <ActivityRow
                key={activity.id}
                activity={activity}
                routineArchived={archived}
                canMoveUp={index > 0}
                canMoveDown={index >= 0 && index < currentIds.length - 1}
                onMove={(direction) =>
                  activityActions.reorder.mutate(
                    { routineId: routine.id, ids: moved(currentIds, activity.id, direction) },
                    { onError: errorToast },
                  )
                }
                onTogglePause={() =>
                  activityActions.update.mutate(
                    { id: activity.id, is_active: !activity.is_active },
                    {
                      onSuccess: () =>
                        toast(
                          activity.is_active
                            ? `Paused “${activity.name}”`
                            : `Resumed “${activity.name}”`,
                        ),
                      onError: errorToast,
                    },
                  )
                }
                onRestore={() =>
                  activityActions.restore.mutate(activity.id, {
                    onSuccess: () => toast(`Restored “${activity.name}”`),
                    onError: errorToast,
                  })
                }
                onEdit={() => onEditActivity(activity)}
                onArchive={() => onArchiveActivity(activity)}
                onDelete={() => onDeleteActivity(activity)}
              />
            );
          })}
        </ListPanel>
      )}
    </section>
  );
}

function ActivityRow({
  activity,
  routineArchived,
  canMoveUp,
  canMoveDown,
  onMove,
  onTogglePause,
  onRestore,
  onEdit,
  onArchive,
  onDelete,
}: {
  activity: Activity;
  routineArchived: boolean;
  canMoveUp: boolean;
  canMoveDown: boolean;
  onMove: (direction: -1 | 1) => void;
  onTogglePause: () => void;
  onRestore: () => void;
  onEdit: () => void;
  onArchive: () => void;
  onDelete: () => void;
}) {
  const archived = !!activity.archived_at;
  const editable = !archived && !routineArchived;
  const status = archived ? "Archived" : activity.is_active ? "Active" : "Paused";

  return (
    <li className={cn("flex items-center gap-3 px-4 py-3", archived && "opacity-60")}>
      <span
        className={cn(
          "flex size-9 shrink-0 items-center justify-center rounded bg-surface-container-low",
          activity.is_active && !archived ? "text-primary" : "text-on-surface-variant",
        )}
      >
        <ActivityIcon name={activity.icon} className="size-[18px]" />
      </span>
      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="truncate text-body-md text-on-surface">{activity.name}</span>
        <span className="truncate text-body-sm text-on-surface-variant">
          {describeRecurrence(activity.recurrence)}
        </span>
      </span>
      <Pill
        tone={status === "Active" ? "accent" : status === "Archived" ? "warning" : "neutral"}
        className="hidden sm:inline-flex"
      >
        {status}
      </Pill>
      <span className="flex items-center">
        {editable && (
          <>
            <RowIconButton label={`Edit ${activity.name}`} onClick={onEdit}>
              <Pencil />
            </RowIconButton>
            <RowIconButton label={`Archive ${activity.name}`} onClick={onArchive}>
              <Archive />
            </RowIconButton>
          </>
        )}
        {archived && !routineArchived && (
          <Button variant="secondary" size="sm" onClick={onRestore}>
            <ArchiveRestore /> Restore
          </Button>
        )}
        <MoreMenu label={`More actions for ${activity.name}`}>
          {editable && (
            <>
              <DropdownMenuItem disabled={!canMoveUp} onSelect={() => onMove(-1)}>
                <ArrowUp /> Move up
              </DropdownMenuItem>
              <DropdownMenuItem disabled={!canMoveDown} onSelect={() => onMove(1)}>
                <ArrowDown /> Move down
              </DropdownMenuItem>
              <DropdownMenuItem onSelect={onTogglePause}>
                {activity.is_active ? <Pause /> : <Play />}
                {activity.is_active ? "Pause" : "Resume"}
              </DropdownMenuItem>
              <DropdownMenuSeparator />
            </>
          )}
          <DropdownMenuItem variant="destructive" onSelect={onDelete}>
            <Trash2 /> Delete activity
          </DropdownMenuItem>
        </MoreMenu>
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
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label.split(" ")[0]}
      onClick={onClick}
      className="rounded p-1.5 text-on-surface-variant transition-colors hover:bg-surface-container hover:text-on-surface [&_svg]:size-4"
    >
      {children}
    </button>
  );
}

function MoreMenu({ label, children }: { label: string; children: ReactNode }) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <button
          type="button"
          aria-label={label}
          className="rounded p-1.5 text-on-surface-variant transition-colors hover:bg-surface-container hover:text-on-surface data-[state=open]:bg-surface-container [&_svg]:size-4"
        >
          <Ellipsis />
        </button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-44">
        {children}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

const CONFIRM_COPY: Record<
  Confirm["kind"],
  (name: string) => { title: string; body: string; action: string }
> = {
  "archive-routine": (name) => ({
    title: `Archive “${name}”?`,
    body: "Its activities stop appearing on Today. Everything, including history, is kept, and you can restore it later.",
    action: "Archive",
  }),
  "delete-routine": (name) => ({
    title: `Delete “${name}” permanently?`,
    body: "This removes the routine and its activities. Routines with completion history can't be deleted; archive them instead.",
    action: "Delete",
  }),
  "archive-activity": (name) => ({
    title: `Archive “${name}”?`,
    body: "It stops appearing on Today. Its history stays in your statistics, and you can restore it later.",
    action: "Archive",
  }),
  "delete-activity": (name) => ({
    title: `Delete “${name}” permanently?`,
    body: "Activities with completion history can't be deleted; archive them instead.",
    action: "Delete",
  }),
};

function ConfirmDialog({
  confirm,
  onClose,
  onConfirm,
}: {
  confirm?: Confirm;
  onClose: () => void;
  onConfirm: () => void;
}) {
  const name = confirm ? ("routine" in confirm ? confirm.routine.name : confirm.activity.name) : "";
  const copy = confirm ? CONFIRM_COPY[confirm.kind](name) : undefined;
  const destructive = confirm?.kind.startsWith("delete");
  return (
    <AlertDialog open={!!confirm} onOpenChange={(open) => !open && onClose()}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{copy?.title}</AlertDialogTitle>
          <AlertDialogDescription>{copy?.body}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>Cancel</AlertDialogCancel>
          <AlertDialogAction variant={destructive ? "destructive" : "primary"} onClick={onConfirm}>
            {copy?.action}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
