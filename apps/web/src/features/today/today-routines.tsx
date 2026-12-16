"use client";

import { CirclePlus, Repeat } from "lucide-react";
import Link from "next/link";
import { toast } from "sonner";

import { ActivityIcon } from "@/components/pulse/activity-icon";
import { RoutineRing } from "@/components/pulse/checks";
import { SectionHeading } from "@/components/pulse/panel";
import { Pill } from "@/components/pulse/pill";
import { ProgressBar } from "@/components/pulse/progress-bar";
import { EmptyState, ErrorState, ListSkeleton } from "@/components/pulse/states";
import { Button } from "@/components/ui/button";
import { useActivityActions } from "@/features/routines/api";
import { ApiError } from "@/lib/api/client";
import type { AgendaItem } from "@/lib/api/types";

import type { useToday } from "./api";
import { describeRecurrence } from "@/lib/recurrence";
import { cn } from "@/lib/utils";

import { checkAction, useToggleActivity } from "./api";
import { HeadingLink, ListCard, QuickAdd } from "./parts";

/** "Today's routines": what the recurrence engine expects today, with one-tap check-off. */
export function TodayRoutines({ day }: { day: ReturnType<typeof useToday> }) {
  const toggle = useToggleActivity();
  const activityActions = useActivityActions();

  const rows =
    day.data?.routines.flatMap((r) => r.items.map((item) => ({ item, routine: r }))) ?? [];
  const summary = day.data?.summary.routines ?? { total: 0, completed: 0 };
  const today = day.data?.date ?? "";
  // Quick-add goes to the first active routine, even if nothing in it is due today.
  const firstRoutine = day.data?.active_routines[0];
  const hasRoutines = (day.data?.active_routines.length ?? 0) > 0;

  return (
    <section aria-labelledby="today-routines" className="flex flex-col gap-3">
      <SectionHeading
        id="today-routines"
        title="Today's routines"
        badge={
          <Pill tone="accent" mono>
            {summary.completed}/{summary.total} today
          </Pill>
        }
        action={<HeadingLink href="/routines">Manage</HeadingLink>}
      />
      <ListCard
        footer={
          firstRoutine ? (
            <QuickAdd
              placeholder={`Add daily activity to ${firstRoutine.name}…`}
              icon={<CirclePlus />}
              onSubmit={(name) =>
                activityActions.create.mutate(
                  { routine_id: firstRoutine.id, name, recurrence: { type: "daily" } },
                  {
                    onSuccess: () => toast.success(`Added “${name}”`),
                    onError: (error) =>
                      toast.error(error instanceof ApiError ? error.message : "Couldn't add it."),
                  },
                )
              }
            />
          ) : null
        }
      >
        {day.isPending ? (
          <ListSkeleton rows={3} className="rounded-none border-0" />
        ) : day.isError ? (
          <ErrorState className="rounded-none border-0" onRetry={() => day.refetch()} />
        ) : !hasRoutines ? (
          <EmptyState
            className="rounded-none border-0"
            icon={<Repeat />}
            title="Create your first routine"
            description="Routines hold recurring activities, like reading or a workout. They show up here on the days they're scheduled."
            action={
              <Button asChild size="sm">
                <Link href="/routines">Set up a routine</Link>
              </Button>
            }
          />
        ) : rows.length === 0 ? (
          <EmptyState
            className="rounded-none border-0"
            title="No routine activities today"
            description="Activities show up here on the days they're scheduled."
          />
        ) : (
          <ul className="divide-y divide-hairline">
            {rows.map(({ item, routine }) => (
              <ActivityCheckRow
                key={item.activity.id}
                item={item}
                routineName={routine.name}
                today={today}
                onToggle={(action) => toggle.mutate({ item, action, today })}
              />
            ))}
          </ul>
        )}
      </ListCard>
    </section>
  );
}

function ActivityCheckRow({
  item,
  routineName,
  today,
  onToggle,
}: {
  item: AgendaItem;
  routineName: string;
  today: string;
  onToggle: (action: Exclude<ReturnType<typeof checkAction>, { kind: "none" }>) => void;
}) {
  const { activity, occurrence: o } = item;
  const action = checkAction(item, today);
  const periodDone = o.status === "completed";
  const checked = o.completed_on_date || periodDone;
  const flexible = activity.recurrence.type === "times_per_week";
  const tag =
    activity.recurrence.type === "weekly"
      ? "This week"
      : activity.recurrence.type === "monthly"
        ? "This month"
        : null;

  return (
    <li className="flex items-center gap-3 px-4 py-3 transition-colors duration-[120ms] hover:bg-surface-container-low/60">
      <button
        type="button"
        role="checkbox"
        aria-checked={checked}
        aria-disabled={action.kind === "none" || undefined}
        title={action.kind === "none" ? action.reason : undefined}
        onClick={() => action.kind !== "none" && onToggle(action)}
        className="group flex min-w-0 flex-1 items-start gap-3 text-left aria-disabled:cursor-default"
      >
        <RoutineRing checked={checked} className="mt-0.5" />
        <ActivityIcon
          name={activity.icon}
          className="mt-0.5 size-[18px] shrink-0 text-on-surface-variant"
        />
        <span className="flex min-w-0 flex-col">
          <span
            className={cn(
              "truncate text-body-md",
              periodDone ? "text-on-surface-variant line-through" : "text-on-surface",
            )}
          >
            {activity.name}
          </span>
          {flexible ? (
            <span className="mt-1 flex min-w-0 items-center gap-2">
              <ProgressBar
                value={(o.completed_count / o.target_count) * 100}
                className="h-1 w-20 shrink-0"
              />
              <span className="truncate font-mono text-mono-sm text-on-surface-variant">
                {o.completed_count}/{o.target_count} completed this week
              </span>
            </span>
          ) : (
            <span className="truncate text-label-sm text-on-surface-variant">
              {routineName} · {describeRecurrence(activity.recurrence)}
            </span>
          )}
        </span>
      </button>
      {tag && (
        <span className="shrink-0 font-mono text-mono-sm text-on-surface-variant">{tag}</span>
      )}
    </li>
  );
}
