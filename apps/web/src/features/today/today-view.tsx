"use client";

import { ArrowRight, Check, CirclePlus, Plus, RotateCcw, Trash2 } from "lucide-react";
import Link from "next/link";
import { type ReactNode, type Ref, useMemo, useRef, useState } from "react";

import { MobileFab, PageContainer } from "@/components/layout/app-shell";
import { ActivityIcon } from "@/components/pulse/activity-icon";
import { RoutineRing, TaskCheckbox } from "@/components/pulse/checks";
import { PageHeader } from "@/components/pulse/page-header";
import { SampleDataNote } from "@/components/pulse/sample-note";
import { Panel, SectionHeading } from "@/components/pulse/panel";
import { Pill } from "@/components/pulse/pill";
import { ProgressBar } from "@/components/pulse/progress-bar";
import { EmptyState } from "@/components/pulse/states";
import { Button } from "@/components/ui/button";
import { useDemoStore } from "@/features/demo/store";
import { type Activity, describeRecurrence, formatClock, type Task } from "@/features/demo/types";
import { useMe } from "@/lib/auth/hooks";
import { addDays, firstName, formatMonthDay, formatShortDate, greeting } from "@/lib/dates";
import { cn } from "@/lib/utils";

export function TodayView() {
  const { data: user } = useMe();
  const store = useDemoStore();
  const taskInput = useRef<HTMLInputElement>(null);
  const now = useMemo(() => new Date(), []);
  const tz = user?.timezone;

  const routineRows = store.today.flatMap((row) => {
    const activity = store.activities.find((a) => a.id === row.activityId);
    return activity ? [{ row, activity }] : [];
  });
  const doneRoutines = routineRows.filter((r) => r.row.done).length;
  const routineName = (activity: Activity) =>
    store.routines.find((r) => r.id === activity.routineId)?.name ?? "Routine";

  const todayTasks = store.tasks.filter((t) => t.bucket === "today");
  const backlog = todayTasks.filter((t) => t.backlogFrom && !t.done);
  const scheduled = todayTasks.filter((t) => !t.backlogFrom);
  const doneTasks = todayTasks.filter((t) => t.done).length;
  const tomorrowCount = store.tasks.filter((t) => t.bucket === "tomorrow").length;
  const defaultRoutine = store.routines[0];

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
        Sample data. Routine tracking and tasks connect to your account in the next phases; your
        real routines are on the Routines page.
      </SampleDataNote>

      <Panel
        role="region"
        aria-label="Daily progress"
        className="grid grid-cols-1 gap-4 p-4 md:grid-cols-2 lg:p-6"
      >
        <ProgressSummary
          label="Routines"
          done={doneRoutines}
          total={routineRows.length}
          unit="routine activities"
          note={`${routineRows.length - doneRoutines} scheduled left`}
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
        <section aria-labelledby="today-routines" className="flex flex-col gap-3">
          <SectionHeading
            id="today-routines"
            title="Today's routines"
            badge={
              <Pill tone="accent" mono>
                {doneRoutines}/{routineRows.length} today
              </Pill>
            }
            action={<HeadingLink href="/routines">Manage</HeadingLink>}
          />
          <ListCard
            footer={
              <QuickAdd
                placeholder={`Add activity to ${defaultRoutine?.name ?? "your routine"}…`}
                icon={<CirclePlus />}
                onSubmit={(name) =>
                  store.addActivity({
                    routineId: defaultRoutine?.id ?? "",
                    name,
                    icon: "",
                    recurrence: { type: "daily" },
                    active: true,
                  })
                }
              />
            }
          >
            {routineRows.length === 0 ? (
              <EmptyState
                className="rounded-none border-0"
                title="No routine activities today"
                description="Activities show up here on the days they're scheduled."
              />
            ) : (
              <ul className="divide-y divide-hairline">
                {routineRows.map(({ row, activity }) => (
                  <li
                    key={row.activityId}
                    className="flex items-center gap-3 px-4 py-3 transition-colors duration-[120ms] hover:bg-surface-container-low/60"
                  >
                    <button
                      type="button"
                      role="checkbox"
                      aria-checked={row.done}
                      onClick={() => store.toggleActivity(row.activityId)}
                      className="group flex min-w-0 flex-1 items-start gap-3 text-left"
                    >
                      <RoutineRing checked={row.done} className="mt-0.5" />
                      <ActivityIcon
                        name={activity.icon}
                        className="mt-0.5 size-[18px] shrink-0 text-on-surface-variant"
                      />
                      <span className="flex min-w-0 flex-col">
                        <span
                          className={cn(
                            "truncate text-body-md",
                            row.done ? "text-on-surface-variant line-through" : "text-on-surface",
                          )}
                        >
                          {activity.name}
                        </span>
                        {activity.recurrence.type === "weekly_target" ? (
                          <span className="mt-1 flex min-w-0 items-center gap-2">
                            <ProgressBar
                              value={
                                ((activity.weekCompleted ?? 0) / activity.recurrence.timesPerWeek) *
                                100
                              }
                              className="h-1 w-20 shrink-0"
                            />
                            <span className="truncate font-mono text-mono-sm text-on-surface-variant">
                              {activity.weekCompleted ?? 0}/{activity.recurrence.timesPerWeek}{" "}
                              completed this week
                            </span>
                          </span>
                        ) : (
                          <span className="truncate text-label-sm text-on-surface-variant">
                            {routineName(activity)} · {describeRecurrence(activity.recurrence)}
                          </span>
                        )}
                      </span>
                    </button>
                    <span className="shrink-0 font-mono text-mono-sm text-on-surface-variant">
                      {row.tag}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </ListCard>
        </section>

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

function HeadingLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link
      href={href}
      className="text-label-sm text-on-surface-variant transition-colors hover:text-on-surface"
    >
      {children}
    </Link>
  );
}

/** List panel whose last row is an inline quick-add form (Stitch Today lists). */
function ListCard({ children, footer }: { children: ReactNode; footer: ReactNode }) {
  return (
    <div className="overflow-hidden rounded-lg border border-hairline bg-card">
      {children}
      <div className="border-t border-hairline">{footer}</div>
    </div>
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

function QuickAdd({
  placeholder,
  icon,
  onSubmit,
  inputRef,
}: {
  placeholder: string;
  icon: ReactNode;
  onSubmit: (value: string) => void;
  inputRef?: Ref<HTMLInputElement>;
}) {
  const [value, setValue] = useState("");
  return (
    <form
      className="flex items-center gap-3 bg-surface-container-low/40 px-4 py-2"
      onSubmit={(event) => {
        event.preventDefault();
        const trimmed = value.trim();
        if (!trimmed) return;
        onSubmit(trimmed);
        setValue("");
      }}
    >
      <span className="text-on-surface-variant [&_svg]:size-[18px]" aria-hidden>
        {icon}
      </span>
      <input
        ref={inputRef}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        placeholder={placeholder}
        aria-label={placeholder.replace("…", "")}
        maxLength={200}
        className="min-w-0 flex-1 bg-transparent p-1 text-body-md text-on-surface outline-none placeholder:text-on-surface-variant"
      />
      <button
        type="submit"
        disabled={!value.trim()}
        className="shrink-0 rounded px-3 py-1 text-label-sm text-primary transition-colors hover:bg-secondary-container/60 disabled:opacity-50"
      >
        Add
      </button>
    </form>
  );
}
