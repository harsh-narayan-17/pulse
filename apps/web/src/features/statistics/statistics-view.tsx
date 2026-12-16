"use client";

import { BarChart3, CalendarDays, CalendarRange, Lock } from "lucide-react";
import { Fragment, useState } from "react";

import { PageContainer } from "@/components/layout/app-shell";
import { ActivityIcon } from "@/components/pulse/activity-icon";
import { PageHeader } from "@/components/pulse/page-header";
import { Panel, SectionHeading } from "@/components/pulse/panel";
import { Pill } from "@/components/pulse/pill";
import { SegmentedTabs } from "@/components/pulse/segmented-tabs";
import { EmptyState, ErrorState, ListSkeleton } from "@/components/pulse/states";
import { UpgradeDialog } from "@/components/pulse/upgrade-dialog";
import { Button } from "@/components/ui/button";
import { useEntitlements } from "@/features/routines/api";
import type { ActivityStats, RateStat, Statistics, StatsRange, StreakStat } from "@/lib/api/types";
import { formatDateOnly } from "@/lib/dates";
import { describeRecurrence } from "@/lib/recurrence";
import { cn } from "@/lib/utils";

import { useStatistics, useStatsSummary } from "./api";
import { BarTrend, HeatmapLegend, LineTrend, MonthHeatmap, type Point } from "./charts";

const UPGRADE_BENEFITS = [
  "Completion history and streaks",
  "Weekly and monthly trends",
  "Statistics for every routine and activity",
  "Multiple routines",
];

/** 0.625 -> "63%"; null -> "—" (nothing expected yet). */
function percent(rate: number | null): string {
  return rate === null ? "—" : `${Math.round(rate * 100)}%`;
}

function days(n: number): string {
  return `${n} ${n === 1 ? "day" : "days"}`;
}

const shortDate = (iso: string) => formatDateOnly(iso, { month: "short", day: "numeric" });

export function StatisticsView() {
  const entitlements = useEntitlements();
  const [range, setRange] = useState<StatsRange>("week");
  const premium = entitlements.data?.historical_analytics ?? false;

  return (
    <PageContainer>
      <PageHeader
        title="Statistics"
        description="Personal consistency and completion history."
        actions={
          premium && (
            <SegmentedTabs
              label="Statistics range"
              value={range}
              onChange={setRange}
              options={[
                {
                  value: "week",
                  label: "Weekly",
                  icon: <CalendarDays className="size-4" aria-hidden />,
                },
                {
                  value: "month",
                  label: "Monthly",
                  icon: <CalendarRange className="size-4" aria-hidden />,
                },
              ]}
            />
          )
        }
      />
      {entitlements.isPending ? (
        <ListSkeleton rows={4} />
      ) : entitlements.isError ? (
        <ErrorState onRetry={() => entitlements.refetch()} />
      ) : premium ? (
        <PremiumStatistics range={range} />
      ) : (
        <FreeStatistics />
      )}
    </PageContainer>
  );
}

function Metric({
  label,
  value,
  note,
  tone = "default",
}: {
  label: string;
  value: string;
  note: string;
  tone?: "default" | "positive";
}) {
  return (
    <Panel className="flex flex-col gap-1 p-4">
      <span className="text-label-sm text-on-surface-variant">{label}</span>
      <span className="text-headline-lg text-on-surface tabular-nums">{value}</span>
      <span
        className={cn(
          "font-mono text-mono-sm",
          tone === "positive" ? "text-primary" : "text-on-surface-variant",
        )}
      >
        {note}
      </span>
    </Panel>
  );
}

// --- Free ---------------------------------------------------------------------------

function FreeStatistics() {
  const summary = useStatsSummary();
  const [upgradeOpen, setUpgradeOpen] = useState(false);
  const data = summary.data;

  return (
    <>
      {summary.isPending ? (
        <ListSkeleton rows={2} />
      ) : summary.isError || !data ? (
        <ErrorState onRetry={() => summary.refetch()} />
      ) : (
        <div className="grid grid-cols-2 gap-3">
          <Metric
            label="Routine completion"
            value={percent(data.routine_completion.rate)}
            note={
              data.routine_completion.expected
                ? `${data.routine_completion.completed} of ${data.routine_completion.expected} this week`
                : "Nothing due yet this week"
            }
          />
          <Metric
            label="Tasks completed"
            value={String(data.tasks_completed)}
            note={`This week, since ${shortDate(data.window.start)}`}
          />
        </div>
      )}

      <Panel
        role="region"
        aria-label="Premium statistics"
        className="flex flex-col items-center gap-3 px-6 py-10 text-center"
      >
        <span className="flex size-10 items-center justify-center rounded-full bg-primary-container text-on-primary-container">
          <Lock className="size-5" aria-hidden />
        </span>
        <h2 className="text-title-sm text-on-surface">History and trends are part of Premium</h2>
        <p className="max-w-md text-body-sm text-on-surface-variant">
          See your month at a glance, weekly and monthly trends, streaks, and how each routine and
          activity is going, calculated from every day you&apos;ve tracked.
        </p>
        <Button size="lg" onClick={() => setUpgradeOpen(true)}>
          See Premium
        </Button>
      </Panel>

      <UpgradeDialog
        open={upgradeOpen}
        onOpenChange={setUpgradeOpen}
        title="Unlock your history"
        description="Premium adds routine-specific statistics and historical trends, calculated from every day you've tracked."
        benefits={UPGRADE_BENEFITS}
      />
    </>
  );
}

// --- Premium ------------------------------------------------------------------------

function changeNote(
  current: RateStat,
  previous: RateStat,
  period: string,
): {
  note: string;
  positive: boolean;
} {
  if (current.rate === null) return { note: "Not enough history yet", positive: false };
  if (previous.rate === null) return { note: `No data for the ${period} before`, positive: false };
  const delta = Math.round((current.rate - previous.rate) * 100);
  return {
    note: `${delta >= 0 ? "+" : ""}${delta}% vs the ${period} before`,
    positive: delta >= 0,
  };
}

function streakNote(streak: StreakStat, empty: string): string {
  if (!streak.length || !streak.start || !streak.end) return empty;
  return streak.start === streak.end
    ? shortDate(streak.start)
    : `${shortDate(streak.start)} – ${shortDate(streak.end)}`;
}

function PremiumStatistics({ range }: { range: StatsRange }) {
  const stats = useStatistics(range);
  if (stats.isPending) return <ListSkeleton rows={5} />;
  if (stats.isError || !stats.data) return <ErrorState onRetry={() => stats.refetch()} />;
  return <PremiumContent data={stats.data} />;
}

function PremiumContent({ data }: { data: Statistics }) {
  const weekly = data.range === "week";
  const period = weekly ? "7 days" : "4 weeks";
  const change = changeNote(data.routine_completion, data.previous_routine_completion, period);

  const trendLabel = (w: { start: string; end: string }) =>
    weekly
      ? formatDateOnly(w.start, { weekday: "short", month: "short", day: "numeric" })
      : `${shortDate(w.start)} – ${shortDate(w.end)}`;
  const routinePoints: Point[] = data.trend.map((p) => ({
    label: trendLabel(p.window),
    short: weekly
      ? formatDateOnly(p.window.start, { weekday: "narrow" })
      : shortDate(p.window.start),
    value: p.routine_completion.rate === null ? null : Math.round(p.routine_completion.rate * 100),
  }));
  const taskPoints: Point[] = data.trend.map((p, i) => ({
    label: trendLabel(p.window),
    short: routinePoints[i]!.short,
    value: p.tasks_completed,
  }));
  const todayDay = Number(data.today.slice(8, 10));
  const monthLabel = formatDateOnly(data.month.start, { month: "long" });

  return (
    <>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Metric
          label="Routine completion"
          value={percent(data.routine_completion.rate)}
          note={change.note}
          tone={change.positive ? "positive" : "default"}
        />
        <Metric
          label="Current streak"
          value={days(data.current_streak.length)}
          note={
            data.current_streak.start
              ? `Since ${shortDate(data.current_streak.start)}`
              : "Complete a full day to start one"
          }
        />
        <Metric
          label="Longest streak"
          value={days(data.longest_streak.length)}
          note={streakNote(data.longest_streak, "Nothing yet")}
        />
        <Metric
          label="Tasks completed"
          value={String(data.tasks_completed)}
          note={`Last ${period} · ${data.previous_tasks_completed} before`}
        />
      </div>

      <Panel className="flex flex-col gap-4 p-4 lg:p-6">
        <SectionHeading
          level="title"
          title={`${monthLabel} consistency`}
          action={<HeatmapLegend />}
        />
        <MonthHeatmap
          monthLabel={monthLabel}
          today={todayDay}
          days={data.heatmap.map((h) => ({
            day: Number(h.date.slice(8, 10)),
            level: h.level,
            completed: h.completed,
            expected: h.expected,
          }))}
        />
      </Panel>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Panel className="flex flex-col gap-4 p-4">
          <SectionHeading
            level="title"
            title="Routine completion trend"
            action={<ChartHint>{weekly ? "Last 7 days" : "Last 4 weeks"}</ChartHint>}
          />
          <BarTrend
            key={data.range}
            points={routinePoints}
            partialLast
            caption="Routine completion by period"
          />
        </Panel>
        <Panel className="flex flex-col gap-4 p-4">
          <SectionHeading
            level="title"
            title="Tasks completed"
            action={
              <ChartHint>
                {data.tasks_completed} in {period}
              </ChartHint>
            }
          />
          <LineTrend key={data.range} points={taskPoints} caption="Tasks completed by period" />
        </Panel>
      </div>

      <RoutineAnalytics data={data} />
    </>
  );
}

function RoutineAnalytics({ data }: { data: Statistics }) {
  return (
    <section aria-labelledby="analytics-heading" className="flex flex-col gap-3">
      <SectionHeading
        id="analytics-heading"
        title="Routine & activity analytics"
        badge={
          <Pill tone="accent" mono>
            Premium
          </Pill>
        }
        hint={data.range === "week" ? "Last 7 days" : "Last 4 weeks"}
      />
      {data.routines.length === 0 ? (
        <EmptyState
          icon={<BarChart3 />}
          title="No routine history yet"
          description="Statistics appear here once you've tracked a few days."
        />
      ) : (
        <Panel className="overflow-x-auto">
          <table className="block w-full text-left sm:table">
            <thead className="sr-only">
              <tr>
                <th scope="col">Activity</th>
                <th scope="col">Completion</th>
                <th scope="col">Streak</th>
                <th scope="col">Recent</th>
              </tr>
            </thead>
            <tbody className="block sm:table-row-group">
              {data.routines.map((routine) => (
                <Fragment key={routine.id}>
                  <tr className="flex items-center justify-between gap-3 border-b border-hairline bg-surface-container-low sm:table-row">
                    <th
                      scope="rowgroup"
                      colSpan={3}
                      className="px-4 py-2 text-title-sm text-on-surface"
                    >
                      <span className="flex items-center gap-2">
                        {routine.name}
                        {routine.archived && <Pill>Archived</Pill>}
                      </span>
                    </th>
                    <td className="px-4 py-2 text-right font-mono text-mono-sm text-primary">
                      {routine.completion.rate === null
                        ? "No data yet"
                        : `${percent(routine.completion.rate)} routine completion`}
                    </td>
                  </tr>
                  {routine.activities.map((activity) => (
                    <ActivityRow key={activity.id} activity={activity} />
                  ))}
                </Fragment>
              ))}
            </tbody>
          </table>
        </Panel>
      )}
    </section>
  );
}

function ActivityRow({ activity }: { activity: ActivityStats }) {
  const unit = activity.recurrence.type === "monthly" ? "month" : "week";
  const recent = activity.recent_periods;
  return (
    // Phones stack each row (name, then the numbers); wider screens show columns.
    <tr className="flex flex-wrap items-center gap-x-4 border-b border-hairline px-4 py-3 last:border-0 sm:table-row sm:p-0">
      <th scope="row" className="w-full pb-2 font-normal sm:w-auto sm:px-4 sm:py-3">
        <span className="flex items-center gap-3">
          <ActivityIcon
            name={activity.icon}
            className="size-[18px] shrink-0 text-on-surface-variant"
          />
          <span className="text-body-md text-on-surface">
            {activity.name} · {describeRecurrence(activity.recurrence)}
          </span>
          {activity.archived ? <Pill>Archived</Pill> : !activity.is_active && <Pill>Paused</Pill>}
        </span>
      </th>
      <td
        className="font-mono text-mono-sm text-on-surface sm:px-4 sm:py-3"
        title={`${activity.completion.completed} of ${activity.completion.expected}`}
      >
        {percent(activity.completion.rate)}
      </td>
      <td className="font-mono text-mono-sm whitespace-nowrap text-on-surface-variant sm:px-4 sm:py-3">
        {activity.measure === "day"
          ? `${activity.current_streak.length}d streak`
          : recent.expected
            ? `${recent.completed}/${recent.expected} ${unit}s hit`
            : `No full ${unit}s yet`}
      </td>
      <td className="ml-auto sm:px-4 sm:py-3">
        {activity.measure === "day" ? (
          <HistoryDots history={activity.history} />
        ) : (
          <span className="block text-right font-mono text-mono-sm text-on-surface-variant">
            {activity.current_target === null
              ? "Not scheduled"
              : `${activity.current_completed}/${activity.current_target} this ${unit}`}
          </span>
        )}
      </td>
    </tr>
  );
}

function ChartHint({ children }: { children: React.ReactNode }) {
  return <span className="font-mono text-mono-sm text-on-surface-variant">{children}</span>;
}

const DOT_LABEL = {
  done: "Done",
  missed: "Missed",
  pending: "Today, not done yet",
} as const;

/** Last 7 days, oldest first. Unscheduled days are hollow and dashed, never "missed". */
function HistoryDots({ history }: { history: ActivityStats["history"] }) {
  return (
    <span className="flex items-center justify-end gap-1.5">
      {history.map(({ date, state }) => {
        const label = `${shortDate(date)}: ${state ? DOT_LABEL[state] : "Not scheduled"}`;
        return (
          <span
            key={date}
            role="img"
            aria-label={label}
            title={label}
            className={cn(
              "size-2.5 rounded-full",
              state === null
                ? "border border-dashed border-outline-variant"
                : state === "done"
                  ? "bg-primary"
                  : state === "pending"
                    ? "border-2 border-primary/50"
                    : "border-2 border-outline-variant",
            )}
          />
        );
      })}
    </span>
  );
}
