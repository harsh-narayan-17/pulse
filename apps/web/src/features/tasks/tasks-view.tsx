"use client";

import {
  ArrowDown,
  ArrowUp,
  CalendarRange,
  EllipsisVertical,
  Inbox,
  ListPlus,
  Plus,
  Trash2,
} from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useMemo, useRef, useState } from "react";

import { MobileFab, PageContainer } from "@/components/layout/app-shell";
import { TaskCheckbox } from "@/components/pulse/checks";
import { selectClass } from "@/components/pulse/form-field";
import { PageHeader } from "@/components/pulse/page-header";
import { ListPanel, Panel, SectionHeading } from "@/components/pulse/panel";
import { Pill } from "@/components/pulse/pill";
import { SegmentedTabs } from "@/components/pulse/segmented-tabs";
import { EmptyState, ErrorState, ListSkeleton } from "@/components/pulse/states";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useMe } from "@/lib/auth/hooks";
import type { Task, TaskBucket, TaskSchedule, TaskSort } from "@/lib/api/types";
import { addDays, formatClock, formatDateOnly, formatLongDate } from "@/lib/dates";
import { cn } from "@/lib/utils";

import { useTaskActions, useTasks } from "./api";
import { EMPTY_SCHEDULE, placementOf, ScheduleFields, type ScheduleValue } from "./schedule-fields";
import { TaskDialog } from "./task-dialog";

const VIEWS: TaskBucket[] = ["today", "tomorrow", "someday"];

export function TasksView() {
  const router = useRouter();
  const params = useSearchParams();
  const requested = params.get("view") as TaskBucket | null;
  const view: TaskBucket = requested && VIEWS.includes(requested) ? requested : "today";
  const [showBacklog, setShowBacklog] = useState(true);
  const [sort, setSort] = useState<TaskSort>("manual");
  const [editing, setEditing] = useState<Task>();
  const titleInput = useRef<HTMLInputElement>(null);
  const { data: user } = useMe();
  const now = useMemo(() => new Date(), []);

  const list = useTasks({ bucket: view, sort });
  // Backlog lives in Today; it's also counted from the other tabs.
  const today = useTasks({ bucket: "today", sort });
  const backlog = (today.data?.items ?? []).filter((t) => t.is_backlog);
  const inView = (list.data?.items ?? []).filter((t) => !t.is_backlog);

  const setView = (next: TaskBucket) =>
    router.replace(next === "today" ? "/tasks" : `/tasks?view=${next}`, { scroll: false });

  const focusComposer = () => {
    titleInput.current?.scrollIntoView({ behavior: "smooth", block: "center" });
    titleInput.current?.focus({ preventScroll: true });
  };

  return (
    <PageContainer width="4xl">
      <PageHeader
        title="Tasks"
        description="Plan one-time work across today, tomorrow, and someday."
        actions={
          <>
            <SegmentedTabs
              label="Task schedule"
              value={view}
              onChange={setView}
              options={[
                { value: "today", label: "TODAY" },
                { value: "tomorrow", label: "TOMORROW" },
                { value: "someday", label: "SOMEDAY" },
              ]}
            />
            {backlog.length > 0 && (
              <button
                type="button"
                aria-pressed={showBacklog && view === "today"}
                onClick={() => {
                  if (view !== "today") {
                    setView("today");
                    setShowBacklog(true);
                  } else setShowBacklog((v) => !v);
                }}
                className="inline-flex items-center gap-1 rounded border border-hairline bg-card px-3 py-1.5 text-label-sm text-on-surface-variant transition-colors hover:text-on-surface aria-pressed:text-on-surface"
              >
                <span className="size-2 rounded-full bg-error" aria-hidden />
                Backlog ({backlog.length})
              </button>
            )}
          </>
        }
      />

      <Composer key={view} defaultMode={view} inputRef={titleInput} />

      {view === "today" && showBacklog && backlog.length > 0 && (
        <section aria-labelledby="backlog-heading" className="flex flex-col gap-3">
          <SectionHeading
            id="backlog-heading"
            title="Backlog"
            tone="error"
            level="title"
            hint="Unfinished from previous days"
          />
          <ListPanel>
            {backlog.map((task) => (
              <BacklogRow key={task.id} task={task} onEdit={() => setEditing(task)} />
            ))}
          </ListPanel>
        </section>
      )}

      <section aria-labelledby="tasks-heading" className="flex flex-col gap-3">
        <SectionHeading
          id="tasks-heading"
          level="title"
          title={
            view === "today"
              ? formatLongDate(now, user?.timezone)
              : view === "tomorrow"
                ? formatLongDate(addDays(now, 1), user?.timezone)
                : "Someday"
          }
          hint={
            view === "tomorrow"
              ? "Moves to Today automatically at midnight"
              : view === "someday"
                ? "No date yet, or later than tomorrow"
                : undefined
          }
          action={
            <span className="flex items-center gap-3">
              <select
                aria-label="Sort tasks"
                value={sort}
                onChange={(e) => setSort(e.target.value as TaskSort)}
                className={cn(selectClass, "w-auto py-1 text-label-sm")}
              >
                <option value="manual">My order</option>
                <option value="due">Due time</option>
                <option value="priority">Priority</option>
                <option value="created">Newest</option>
              </select>
              <span className="font-mono text-mono-sm text-on-surface-variant">
                {inView.length} {inView.length === 1 ? "task" : "tasks"}
              </span>
            </span>
          }
        />
        {list.isPending ? (
          <ListSkeleton rows={4} />
        ) : list.isError ? (
          <ErrorState onRetry={() => list.refetch()} />
        ) : inView.length === 0 ? (
          <EmptyState
            icon={view === "someday" ? <Inbox /> : <CalendarRange />}
            title={
              view === "someday" ? "Nothing parked for later" : `Nothing scheduled for ${view}`
            }
            description="Add a task above. You can move it between days at any time."
          />
        ) : (
          <ListPanel>
            {inView.map((task, index) => (
              <TaskRow
                key={task.id}
                task={task}
                view={view}
                ids={inView.map((t) => t.id)}
                index={index}
                reorderable={sort === "manual" && view !== "someday"}
                onEdit={() => setEditing(task)}
              />
            ))}
          </ListPanel>
        )}
      </section>

      <TaskDialog task={editing} onClose={() => setEditing(undefined)} />
      <MobileFab label="Add task" onClick={focusComposer} icon={<Plus />} />
    </PageContainer>
  );
}

function TaskTitle({ task, onEdit }: { task: Task; onEdit: () => void }) {
  const done = task.status === "completed";
  return (
    <button
      type="button"
      onClick={onEdit}
      aria-label={`Edit "${task.title}"`}
      className="flex min-w-0 flex-1 flex-col text-left"
    >
      <span className="flex items-center gap-2">
        {task.priority !== "normal" && (
          <span
            className={cn(
              "size-1.5 shrink-0 rounded-full",
              task.priority === "high" ? "bg-warning" : "bg-outline-variant",
            )}
            aria-label={`${task.priority} priority`}
            role="img"
          />
        )}
        <span
          className={cn(
            "truncate text-body-md",
            done ? "text-on-surface-variant line-through" : "text-on-surface",
          )}
        >
          {task.title}
        </span>
      </span>
      {task.description && (
        <span className="truncate text-label-sm text-on-surface-variant">{task.description}</span>
      )}
    </button>
  );
}

function TaskRow({
  task,
  view,
  ids,
  index,
  reorderable,
  onEdit,
}: {
  task: Task;
  view: TaskBucket;
  ids: string[];
  index: number;
  reorderable: boolean;
  onEdit: () => void;
}) {
  const { toggle, archive, reorder, update } = useTaskActions();
  const done = task.status === "completed";
  const move = (direction: -1 | 1) => {
    const next = [...ids];
    [next[index], next[index + direction]] = [next[index + direction]!, next[index]!];
    reorder.mutate(next);
  };
  return (
    <li className="group flex items-center gap-3 px-4 py-3 transition-colors hover:bg-surface-container-low">
      <TaskCheckbox
        checked={done}
        onCheckedChange={() => toggle.mutate(task)}
        aria-label={`Mark "${task.title}" ${done ? "not done" : "done"}`}
      />
      <TaskTitle task={task} onEdit={onEdit} />
      {view === "someday" ? (
        <>
          {task.due_date && (
            <span className="font-mono text-mono-sm text-on-surface-variant">
              {formatDateOnly(task.due_date)}
            </span>
          )}
          <MoveButtons
            targets={["today", "tomorrow"]}
            onMove={(schedule) => update.mutate({ id: task.id, schedule })}
          />
        </>
      ) : (
        <span
          className={cn(
            "font-mono text-mono-sm",
            task.is_overdue ? "text-error" : "text-on-surface-variant",
          )}
        >
          {task.due_time ? formatClock(task.due_time) : "Anytime"}
        </span>
      )}
      {reorderable && (
        <>
          <span className="hidden items-center sm:flex">
            <IconButton label="Move up" disabled={index === 0} onClick={() => move(-1)}>
              <ArrowUp />
            </IconButton>
            <IconButton
              label="Move down"
              disabled={index === ids.length - 1}
              onClick={() => move(1)}
            >
              <ArrowDown />
            </IconButton>
          </span>
          {/* Phones: one compact menu instead of two more buttons in the row. */}
          <DropdownMenu>
            <DropdownMenuTrigger
              aria-label={`Reorder "${task.title}"`}
              className="rounded p-1 text-on-surface-variant hover:bg-surface-container sm:hidden"
            >
              <EllipsisVertical className="size-4" />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem disabled={index === 0} onSelect={() => move(-1)}>
                <ArrowUp /> Move up
              </DropdownMenuItem>
              <DropdownMenuItem disabled={index === ids.length - 1} onSelect={() => move(1)}>
                <ArrowDown /> Move down
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </>
      )}
      <IconButton label={`Delete "${task.title}"`} onClick={() => archive.mutate(task)} danger>
        <Trash2 />
      </IconButton>
    </li>
  );
}

function BacklogRow({ task, onEdit }: { task: Task; onEdit: () => void }) {
  const { toggle, update } = useTaskActions();
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3">
      <TaskCheckbox
        checked={false}
        tone="error"
        onCheckedChange={() => toggle.mutate(task)}
        aria-label={`Mark "${task.title}" done`}
      />
      <TaskTitle task={task} onEdit={onEdit} />
      <span className="flex w-full flex-wrap items-center gap-2 pl-7 sm:w-auto sm:pl-0">
        {task.due_date && (
          <Pill tone="error" mono>
            Backlog · {formatDateOnly(task.due_date, { month: "short", day: "numeric" })}
          </Pill>
        )}
        <MoveButtons
          targets={["today", "tomorrow", "someday"]}
          onMove={(schedule) => update.mutate({ id: task.id, schedule })}
        />
      </span>
    </li>
  );
}

function IconButton({
  label,
  onClick,
  disabled,
  danger,
  children,
}: {
  label: string;
  onClick: () => void;
  disabled?: boolean;
  danger?: boolean;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      disabled={disabled}
      onClick={onClick}
      className={cn(
        "rounded p-1 text-on-surface-variant transition-colors hover:bg-surface-container disabled:opacity-30 disabled:hover:bg-transparent [&_svg]:size-4",
        danger
          ? "hover:text-error focus-visible:opacity-100 lg:opacity-0 lg:group-hover:opacity-100"
          : "hover:text-on-surface",
      )}
    >
      {children}
    </button>
  );
}

const MOVE_LABELS: Record<TaskSchedule, string> = {
  today: "Today",
  tomorrow: "Tomorrow",
  someday: "Someday",
};

function MoveButtons({
  targets,
  onMove,
}: {
  targets: TaskSchedule[];
  onMove: (schedule: TaskSchedule) => void;
}) {
  return (
    <span className="flex items-center gap-1">
      {targets.map((target) => (
        <Button key={target} variant="secondary" size="sm" onClick={() => onMove(target)}>
          {MOVE_LABELS[target]}
        </Button>
      ))}
    </span>
  );
}

function Composer({
  defaultMode,
  inputRef,
}: {
  defaultMode: TaskBucket;
  inputRef: React.Ref<HTMLInputElement>;
}) {
  const { create } = useTaskActions();
  const fresh: ScheduleValue = { ...EMPTY_SCHEDULE, mode: defaultMode };
  const [title, setTitle] = useState("");
  const [details, setDetails] = useState(false);
  const [description, setDescription] = useState("");
  const [schedule, setSchedule] = useState<ScheduleValue>(fresh);

  return (
    <Panel className="p-4">
      <form
        aria-label="Create task"
        className="flex flex-col gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          if (!title.trim()) return;
          create.mutate(
            {
              title: title.trim(),
              description: description.trim() || null,
              priority: schedule.priority,
              ...placementOf(schedule),
            },
            {
              onSuccess: () => {
                setTitle("");
                setDescription("");
                setSchedule((s) => ({ ...s, time: "", priority: "normal" }));
              },
            },
          );
        }}
      >
        <div className="flex items-center gap-2 sm:gap-3">
          <ListPlus className="size-5 shrink-0 text-primary" aria-hidden />
          <input
            ref={inputRef}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Task title — press Enter to add…"
            aria-label="Task title"
            maxLength={500}
            className="min-w-0 flex-1 bg-transparent p-0 text-body-md text-on-surface outline-none placeholder:text-on-surface-variant"
          />
          <button
            type="button"
            aria-expanded={details}
            aria-controls="composer-details"
            onClick={() => setDetails((v) => !v)}
            className="shrink-0 rounded px-2 py-1 text-label-sm text-on-surface-variant hover:bg-surface-container"
          >
            Details
          </button>
          <Button type="submit" className="shrink-0 py-1" disabled={create.isPending}>
            Add task
          </Button>
        </div>
        {details && (
          <div id="composer-details" className="flex flex-col gap-2 border-t border-hairline pt-3">
            <input
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Notes or description…"
              aria-label="Description"
              maxLength={5000}
              className={cn(selectClass, "py-1 text-body-sm placeholder:text-on-surface-variant")}
            />
            <ScheduleFields value={schedule} onChange={setSchedule} />
          </div>
        )}
      </form>
    </Panel>
  );
}
