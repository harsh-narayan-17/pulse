"use client";

import { ArrowRight, Check, Plus, RotateCcw, Trash2 } from "lucide-react";
import Link from "next/link";
import { useMemo, useRef } from "react";

import { MobileFab, PageContainer } from "@/components/layout/app-shell";
import { TaskCheckbox } from "@/components/pulse/checks";
import { PageHeader } from "@/components/pulse/page-header";
import { SampleDataNote } from "@/components/pulse/sample-note";
import { Panel, SectionHeading } from "@/components/pulse/panel";
import { Pill } from "@/components/pulse/pill";
import { ProgressBar } from "@/components/pulse/progress-bar";
import { EmptyState } from "@/components/pulse/states";
import { Button } from "@/components/ui/button";
import { useDemoStore } from "@/features/demo/store";
import { formatClock, type Task } from "@/features/demo/types";
import { useMe } from "@/lib/auth/hooks";
import { addDays, firstName, formatMonthDay, formatShortDate, greeting } from "@/lib/dates";
import { cn } from "@/lib/utils";

import { useTodayAgenda } from "./api";
import { HeadingLink, ListCard, QuickAdd } from "./parts";
import { TodayRoutines } from "./today-routines";

export function TodayView() {
  const { data: user } = useMe();
  const store = useDemoStore();
  const taskInput = useRef<HTMLInputElement>(null);
  const now = useMemo(() => new Date(), []);
  const tz = user?.timezone;

  const routineSummary = useTodayAgenda().data?.summary ?? { total: 0, completed: 0 };

  const todayTasks = store.tasks.filter((t) => t.bucket === "today");
  const backlog = todayTasks.filter((t) => t.backlogFrom && !t.done);
  const scheduled = todayTasks.filter((t) => !t.backlogFrom);
  const doneTasks = todayTasks.filter((t) => t.done).length;
  const tomorrowCount = store.tasks.filter((t) => t.bucket === "tomorrow").length;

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

      <SampleDataNote>
        Tasks are sample data until the next phase. Routines are live: checking one off records it
        on your account.
      </SampleDataNote>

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
          done={doneTasks}
          total={todayTasks.length}
          unit="tasks"
          note={backlog.length ? `${backlog.length} in backlog` : "Nothing overdue"}
          noteTone={backlog.length ? "error" : "default"}
          className="md:border-l md:border-hairline md:pl-6"
        />
      </Panel>

      <div className="grid grid-cols-1 items-start gap-8 lg:grid-cols-2">
        <TodayRoutines />

        <section aria-labelledby="today-tasks" className="flex flex-col gap-3">
          <SectionHeading
            id="today-tasks"
            title="Today's tasks"
            badge={<Pill mono>{todayTasks.length - doneTasks} open</Pill>}
            action={<HeadingLink href="/tasks">All tasks</HeadingLink>}
          />
          <ListCard
            footer={
              <QuickAdd
                inputRef={taskInput}
                placeholder="Add a task for today…"
                icon={<Plus />}
                onSubmit={(title) => store.addTask({ title, bucket: "today" })}
              />
            }
          >
            {todayTasks.length === 0 ? (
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
                Tomorrow · {formatShortDate(addDays(now, 1), tz)}
              </span>
              <span className="font-mono text-mono-sm text-on-surface-variant">
                {tomorrowCount} scheduled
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
  const store = useDemoStore();
  const { data: user } = useMe();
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
        checked={task.done}
        onCheckedChange={() => store.toggleTask(task.id)}
        tone={backlog ? "error" : "default"}
        aria-label={`Mark "${task.title}" ${task.done ? "not done" : "done"}`}
      />
      <span className="flex min-w-0 flex-1 flex-col">
        <span
          className={cn(
            "truncate text-body-md",
            task.done ? "text-on-surface-variant line-through" : "text-on-surface",
          )}
        >
          {task.title}
        </span>
        {backlog && task.backlogFrom && (
          <span className="font-mono text-mono-sm text-error">
            Backlog · Due {formatMonthDay(new Date(`${task.backlogFrom}T12:00:00`), user?.timezone)}
          </span>
        )}
      </span>
      {backlog ? (
        <Button variant="secondary" size="sm" onClick={() => store.moveTask(task.id, "tomorrow")}>
          <RotateCcw /> Reschedule
        </Button>
      ) : (
        <>
          {task.time && (
            <span className="font-mono text-mono-sm text-on-surface-variant">
              {formatClock(task.time)}
            </span>
          )}
          <button
            type="button"
            aria-label={`Delete "${task.title}"`}
            onClick={() => store.deleteTask(task.id)}
            className="rounded p-1 text-on-surface-variant transition-opacity hover:bg-surface-container hover:text-error focus-visible:opacity-100 lg:opacity-0 lg:group-hover:opacity-100"
          >
            <Trash2 className="size-4" />
          </button>
        </>
      )}
    </li>
  );
}
