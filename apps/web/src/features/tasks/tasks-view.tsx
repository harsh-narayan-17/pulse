"use client";

import {
  ArrowDown,
  ArrowUp,
  CalendarRange,
  GripVertical,
  Inbox,
  Plus,
  ListPlus,
  Trash2,
} from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useMemo, useRef, useState } from "react";

import { MobileFab, PageContainer } from "@/components/layout/app-shell";
import { TaskCheckbox } from "@/components/pulse/checks";
import { PageHeader } from "@/components/pulse/page-header";
import { SampleDataNote } from "@/components/pulse/sample-note";
import { ListPanel, Panel, SectionHeading } from "@/components/pulse/panel";
import { Pill } from "@/components/pulse/pill";
import { SegmentedTabs } from "@/components/pulse/segmented-tabs";
import { EmptyState } from "@/components/pulse/states";
import { Button } from "@/components/ui/button";
import { useDemoStore } from "@/features/demo/store";
import { formatClock, type Priority, type Task, type TaskBucket } from "@/features/demo/types";
import { useMe } from "@/lib/auth/hooks";
import { addDays, formatLongDate, formatMonthDay } from "@/lib/dates";
import { cn } from "@/lib/utils";

const VIEWS: TaskBucket[] = ["today", "tomorrow", "someday"];

export function TasksView() {
  const router = useRouter();
  const params = useSearchParams();
  const requested = params.get("view") as TaskBucket | null;
  const view: TaskBucket = requested && VIEWS.includes(requested) ? requested : "today";
  const [showBacklog, setShowBacklog] = useState(true);
  const titleInput = useRef<HTMLInputElement>(null);
  const store = useDemoStore();
  const { data: user } = useMe();
  const now = useMemo(() => new Date(), []);

  const backlog = store.tasks.filter((t) => t.bucket === "today" && t.backlogFrom && !t.done);
  const inView = store.tasks.filter((t) => t.bucket === view && !t.backlogFrom);

  const setView = (next: TaskBucket) =>
    router.replace(next === "today" ? "/tasks" : `/tasks?view=${next}`, {
      scroll: false,
    });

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

      <SampleDataNote>
        Sample data. Tasks connect to your account in a later phase; changes here reset on reload.
      </SampleDataNote>

      <Composer key={view} defaultBucket={view} inputRef={titleInput} />

      {view === "today" && showBacklog && backlog.length > 0 && (
        <section aria-labelledby="backlog-heading" className="flex flex-col gap-3">
          <SectionHeading
            id="backlog-heading"
            title="Backlog"
            tone="error"
            level="title"
            hint="Incomplete from previous days"
          />
          <ListPanel>
            {backlog.map((task) => (
              <li key={task.id} className="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3">
                <TaskCheckbox
                  checked={task.done}
                  tone="error"
                  onCheckedChange={() => store.toggleTask(task.id)}
                  aria-label={`Mark "${task.title}" done`}
                />
                <span className="min-w-0 flex-1 truncate text-body-md text-on-surface">
                  {task.title}
                </span>
                <span className="flex w-full items-center gap-2 pl-7 sm:w-auto sm:pl-0">
                  <Pill tone="error" mono>
                    Backlog ·{" "}
                    {formatMonthDay(new Date(`${task.backlogFrom}T12:00:00`), user?.timezone)}
                  </Pill>
                  <MoveButtons task={task} targets={["today", "tomorrow"]} />
                </span>
              </li>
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
                ? "No date yet"
                : undefined
          }
          action={
            <span className="font-mono text-mono-sm text-on-surface-variant">
              {inView.length} {inView.length === 1 ? "task" : "tasks"}
            </span>
          }
        />
        {inView.length === 0 ? (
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
                first={index === 0}
                last={index === inView.length - 1}
              />
            ))}
          </ListPanel>
        )}
      </section>

      <MobileFab label="Add task" onClick={focusComposer} icon={<Plus />} />
    </PageContainer>
  );
}

function TaskRow({
  task,
  view,
  first,
  last,
}: {
  task: Task;
  view: TaskBucket;
  first: boolean;
  last: boolean;
}) {
  const store = useDemoStore();
  return (
    <li className="group flex items-center gap-3 px-4 py-3 transition-colors hover:bg-surface-container-low">
      {view !== "someday" && (
        <GripVertical
          className="hidden size-4 shrink-0 cursor-grab text-outline-variant sm:block"
          aria-hidden
        />
      )}
      <TaskCheckbox
        checked={task.done}
        onCheckedChange={() => store.toggleTask(task.id)}
        aria-label={`Mark "${task.title}" ${task.done ? "not done" : "done"}`}
      />
      <span className="flex min-w-0 flex-1 flex-col">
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
              task.done ? "text-on-surface-variant line-through" : "text-on-surface",
            )}
          >
            {task.title}
          </span>
        </span>
        {task.description && (
          <span className="truncate text-label-sm text-on-surface-variant">{task.description}</span>
        )}
      </span>
      {view !== "someday" && (
        <span className="font-mono text-mono-sm text-on-surface-variant">
          {task.time ? formatClock(task.time) : "Anytime"}
        </span>
      )}
      {view === "someday" ? (
        <MoveButtons task={task} targets={["today", "tomorrow"]} />
      ) : (
        <span className="hidden items-center sm:flex">
          <IconButton
            label="Move up"
            disabled={first}
            onClick={() => store.reorderTask(task.id, -1)}
          >
            <ArrowUp />
          </IconButton>
          <IconButton
            label="Move down"
            disabled={last}
            onClick={() => store.reorderTask(task.id, 1)}
          >
            <ArrowDown />
          </IconButton>
        </span>
      )}
      <IconButton label={`Delete "${task.title}"`} onClick={() => store.deleteTask(task.id)} danger>
        <Trash2 />
      </IconButton>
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

function MoveButtons({ task, targets }: { task: Task; targets: TaskBucket[] }) {
  const store = useDemoStore();
  return (
    <span className="flex items-center gap-1">
      {targets.map((target) => (
        <Button
          key={target}
          variant="secondary"
          size="sm"
          onClick={() => store.moveTask(task.id, target)}
        >
          {target === "today" ? "Today" : "Tomorrow"}
        </Button>
      ))}
    </span>
  );
}

function Composer({
  defaultBucket,
  inputRef,
}: {
  defaultBucket: TaskBucket;
  inputRef: React.Ref<HTMLInputElement>;
}) {
  const store = useDemoStore();
  const { data: user } = useMe();
  const now = useMemo(() => new Date(), []);
  const [title, setTitle] = useState("");
  const [details, setDetails] = useState(false);
  const [description, setDescription] = useState("");
  const [bucket, setBucket] = useState<TaskBucket>(defaultBucket);
  const [time, setTime] = useState("");
  const [priority, setPriority] = useState<Priority>("normal");
  const field =
    "rounded border border-hairline bg-surface px-2 py-1 text-body-sm text-on-surface outline-none focus:border-primary focus:ring-1 focus:ring-primary";

  return (
    <Panel className="p-4">
      <form
        aria-label="Create task"
        className="flex flex-col gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          if (!title.trim()) return;
          store.addTask({
            title: title.trim(),
            description: description.trim() || undefined,
            bucket,
            time: bucket !== "someday" && time ? time : undefined,
            priority,
          });
          setTitle("");
          setDescription("");
          setTime("");
          setPriority("normal");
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
            maxLength={200}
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
          <Button type="submit" className="shrink-0 py-1">
            Add task
          </Button>
        </div>
        {details && (
          <div
            id="composer-details"
            className="grid grid-cols-1 gap-2 border-t border-hairline pt-3 sm:grid-cols-3"
          >
            <input
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Notes or description…"
              aria-label="Description"
              maxLength={2000}
              className={cn(field, "placeholder:text-on-surface-variant sm:col-span-3")}
            />
            <select
              aria-label="Schedule"
              value={bucket}
              onChange={(e) => setBucket(e.target.value as TaskBucket)}
              className={field}
            >
              <option value="today">Today ({formatMonthDay(now, user?.timezone)})</option>
              <option value="tomorrow">
                Tomorrow ({formatMonthDay(addDays(now, 1), user?.timezone)})
              </option>
              <option value="someday">Someday (No date)</option>
            </select>
            <input
              type="time"
              aria-label="Optional time"
              value={time}
              disabled={bucket === "someday"}
              onChange={(e) => setTime(e.target.value)}
              className={cn(field, "font-mono text-mono-sm disabled:opacity-50")}
            />
            <select
              aria-label="Priority"
              value={priority}
              onChange={(e) => setPriority(e.target.value as Priority)}
              className={field}
            >
              <option value="normal">Priority: Normal</option>
              <option value="high">Priority: High</option>
              <option value="low">Priority: Low</option>
            </select>
          </div>
        )}
      </form>
    </Panel>
  );
}
