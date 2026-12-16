"use client";

import { ArrowRight, CalendarDays, Check, Inbox, Plus, RotateCcw, Sun, Trash2 } from "lucide-react";
import Link from "next/link";
import { useMemo, useRef } from "react";

import { MobileFab, PageContainer } from "@/components/layout/app-shell";
import { TaskCheckbox } from "@/components/pulse/checks";
import { PageHeader } from "@/components/pulse/page-header";
import { Panel, SectionHeading } from "@/components/pulse/panel";
import { Pill } from "@/components/pulse/pill";
import { ProgressBar } from "@/components/pulse/progress-bar";
import { EmptyState, ErrorState, ListSkeleton } from "@/components/pulse/states";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useTaskActions } from "@/features/tasks/api";
import type { Task } from "@/lib/api/types";
import { useMe } from "@/lib/auth/hooks";
import { firstName, formatClock, formatDateOnly, formatShortDate, greeting } from "@/lib/dates";
import { cn } from "@/lib/utils";

import { useToday } from "./api";
import { HeadingLink, ListCard, QuickAdd } from "./parts";
import { TodayRoutines } from "./today-routines";

export function TodayView() {
  const { data: user } = useMe();
  const taskInput = useRef<HTMLInputElement>(null);
  const now = useMemo(() => new Date(), []);
  const tz = user?.timezone;

  // One request for the whole screen; every count comes from the server.
  const day = useToday();
  const routineSummary = day.data?.summary.routines ?? { total: 0, completed: 0 };
  const taskSummary = day.data?.summary.tasks ?? { total: 0, completed: 0, backlog: 0 };
  const todayTasks = day.data?.tasks ?? [];
  const backlog = todayTasks.filter((t) => t.is_backlog);
  const scheduled = todayTasks.filter((t) => !t.is_backlog);
  const { create } = useTaskActions();

  const focusTaskInput = () => {
    taskInput.current?.scrollIntoView({ behavior: "smooth", block: "center" });
    taskInput.current?.focus({ preventScroll: true });
  };

  return (
    <PageContainer>
      <PageHeader
        eyebrow={formatShortDate(now, tz)}
        title={`${greeting(now, tz)}${user ? `, ${firstName(user.name)}` : ""}`}
        actions={
          <Button size="lg" onClick={focusTaskInput}>
            <Plus /> Quick add task
          </Button>
        }
      />

      <Panel
        role="region"
        aria-label="Daily progress"
        className="grid grid-cols-1 gap-4 p-4 md:grid-cols-2 lg:p-6"
      >
        <ProgressSummary
          label="Routines"
          done={routineSummary.completed}
          total={routineSummary.total}
          unit="routine activities"
          note={`${routineSummary.total - routineSummary.completed} scheduled left`}
        />
        <ProgressSummary
          label="Tasks"
          done={taskSummary.completed}
          total={taskSummary.total}
          unit="tasks"
          note={taskSummary.backlog ? `${taskSummary.backlog} in backlog` : "Nothing overdue"}
          noteTone={taskSummary.backlog ? "error" : "default"}
          className="md:border-l md:border-hairline md:pl-6"
        />
      </Panel>

      <div className="grid grid-cols-1 items-start gap-8 lg:grid-cols-2">
        <TodayRoutines day={day} />

        <section aria-labelledby="today-tasks" className="flex flex-col gap-3">
          <SectionHeading
            id="today-tasks"
            title="Today's tasks"
            badge={<Pill mono>{taskSummary.total - taskSummary.completed} open</Pill>}
            action={<HeadingLink href="/tasks">All tasks</HeadingLink>}
          />
          <ListCard
            footer={
              <QuickAdd
                inputRef={taskInput}
                placeholder="Add a task for today…"
                icon={<Plus />}
                onSubmit={(title) => create.mutate({ title, schedule: "today" })}
              />
            }
          >
            {day.isPending ? (
              <ListSkeleton rows={3} className="rounded-none border-0" />
            ) : day.isError ? (
              <ErrorState className="rounded-none border-0" onRetry={() => day.refetch()} />
            ) : todayTasks.length === 0 ? (
              <EmptyState
                className="rounded-none border-0"
                icon={<Check />}
                title="Nothing scheduled for today"
                description="Add a task below, or pull one in from Someday."
              />
            ) : (
              <ul className="divide-y divide-hairline">
                {backlog.map((task) => (
                  <TaskRow key={task.id} task={task} backlog />
                ))}
                {scheduled.map((task) => (
                  <TaskRow key={task.id} task={task} />
                ))}
              </ul>
            )}
          </ListCard>
          <div className="flex items-center justify-between gap-3 rounded-lg border border-hairline bg-surface-container-low/60 px-4 py-3">
            <span className="flex flex-wrap items-center gap-2">
              <span className="text-label-sm text-on-surface">
                Tomorrow
                {day.data && ` · ${formatDateOnly(day.data.tomorrow.date)}`}
              </span>
              <span className="font-mono text-mono-sm text-on-surface-variant">
                {day.data?.tomorrow.pending ?? 0} scheduled
              </span>
            </span>
            <Link
              href="/tasks?view=tomorrow"
              className="inline-flex items-center gap-1 text-label-sm text-primary hover:underline"
            >
              View <ArrowRight className="size-4" aria-hidden />
            </Link>
          </div>
        </section>
      </div>

      <MobileFab label="Quick add task" onClick={focusTaskInput} icon={<Plus />} />
    </PageContainer>
  );
}

function ProgressSummary({
  label,
  done,
  total,
  unit,
  note,
  noteTone = "default",
  className,
}: {
  label: string;
  done: number;
  total: number;
  unit: string;
  note: string;
  noteTone?: "default" | "error";
  className?: string;
}) {
  const percent = total ? Math.round((done / total) * 100) : 0;
  return (
    <div className={cn("flex flex-col gap-2", className)}>
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="text-headline-lg text-on-surface tabular-nums">{percent}%</span>
          <span className="font-mono text-mono-sm text-on-surface-variant">
            {done} / {total} {unit}
          </span>
        </div>
        <span
          className={cn(
            noteTone === "error"
              ? "font-mono text-mono-sm text-error"
              : "text-body-sm text-on-surface-variant",
          )}
        >
          {note}
        </span>
      </div>
      <ProgressBar value={percent} label={`${label} progress`} />
    </div>
  );
}

function TaskRow({ task, backlog = false }: { task: Task; backlog?: boolean }) {
  const { toggle, archive, update } = useTaskActions();
  const done = task.status === "completed";
  return (
    <li
      className={cn(
        "group flex items-center gap-3 px-4 py-3 transition-colors duration-[120ms]",
        backlog
          ? "bg-error-container/20 dark:bg-error-container/15"
          : "hover:bg-surface-container-low/60",
      )}
    >
      <TaskCheckbox
        checked={done}
        onCheckedChange={() => toggle.mutate(task)}
        tone={backlog ? "error" : "default"}
        aria-label={`Mark "${task.title}" ${done ? "not done" : "done"}`}
      />
      <span className="flex min-w-0 flex-1 flex-col">
        <span
          className={cn(
            "truncate text-body-md",
            done ? "text-on-surface-variant line-through" : "text-on-surface",
          )}
        >
          {task.title}
        </span>
        {backlog && task.due_date && (
          <span className="font-mono text-mono-sm text-error">
            Backlog · Due {formatDateOnly(task.due_date, { month: "short", day: "numeric" })}
          </span>
        )}
      </span>
      {backlog ? (
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="secondary" size="sm" aria-label={`Reschedule "${task.title}"`}>
              <RotateCcw /> Reschedule
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onSelect={() => update.mutate({ id: task.id, schedule: "today" })}>
              <Sun /> Today
            </DropdownMenuItem>
            <DropdownMenuItem onSelect={() => update.mutate({ id: task.id, schedule: "tomorrow" })}>
              <CalendarDays /> Tomorrow
            </DropdownMenuItem>
            <DropdownMenuItem onSelect={() => update.mutate({ id: task.id, schedule: "someday" })}>
              <Inbox /> Someday
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      ) : (
        <>
          {task.due_time && (
            <span
              className={cn(
                "font-mono text-mono-sm",
                task.is_overdue ? "text-error" : "text-on-surface-variant",
              )}
            >
              {formatClock(task.due_time)}
            </span>
          )}
          <button
            type="button"
            aria-label={`Delete "${task.title}"`}
            onClick={() => archive.mutate(task)}
            className="rounded p-1 text-on-surface-variant transition-opacity hover:bg-surface-container hover:text-error focus-visible:opacity-100 lg:opacity-0 lg:group-hover:opacity-100"
          >
            <Trash2 className="size-4" />
          </button>
        </>
      )}
    </li>
  );
}
