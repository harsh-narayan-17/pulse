"use client";

import { CalendarDays, CalendarRange, Lock } from "lucide-react";
import { Fragment, useMemo, useState } from "react";

import { PageContainer } from "@/components/layout/app-shell";
import { ActivityIcon } from "@/components/pulse/activity-icon";
import { PageHeader } from "@/components/pulse/page-header";
import { Panel, SectionHeading } from "@/components/pulse/panel";
import { Pill } from "@/components/pulse/pill";
import { SampleDataNote } from "@/components/pulse/sample-note";
import { SegmentedTabs } from "@/components/pulse/segmented-tabs";
import { UpgradeDialog } from "@/components/pulse/upgrade-dialog";
import {
  MOCK_ACTIVITIES,
  MOCK_ACTIVITY_STATS,
  MOCK_MONTH_LEVELS,
  MOCK_ROUTINE_TREND,
  MOCK_ROUTINES,
  MOCK_TASK_TREND,
} from "@/features/demo/mock-data";
import { describeRecurrence } from "@/features/demo/types";
import { useMe } from "@/lib/auth/hooks";
import { addDays } from "@/lib/dates";
import { cn } from "@/lib/utils";

import { BarTrend, HeatmapLegend, LineTrend, MonthHeatmap } from "./charts";

type Range = "weekly" | "monthly";

const MONTHLY_ROUTINE = [72, 81, 78, 84];
const MONTHLY_TASKS = [18, 22, 15, 24];

/** Parts of "today" in the user's timezone. */
function zonedParts(date: Date, timeZone?: string) {
  const parts = new Intl.DateTimeFormat("en-US", {
    year: "numeric",
    month: "long",
    day: "numeric",
    timeZone,
  }).formatToParts(date);
  const get = (type: string) => parts.find((p) => p.type === type)?.value ?? "";
  const year = Number(get("year"));
  const monthName = get("month");
  const day = Number(get("day"));
  const monthIndex = new Date(`${monthName} 1, ${year}`).getMonth();
  return {
    year,
    monthName,
    day,
    daysInMonth: new Date(year, monthIndex + 1, 0).getDate(),
  };
}

export function StatisticsView() {
  const [range, setRange] = useState<Range>("weekly");
  const [upgradeOpen, setUpgradeOpen] = useState(false);
  const store = { routines: MOCK_ROUTINES, activities: MOCK_ACTIVITIES };
  const { data: user } = useMe();
  const now = useMemo(() => new Date(), []);
  const today = zonedParts(now, user?.timezone);
  const weekly = range === "weekly";

  // Weekly view: the last 7 days ending today (today still in progress).
  const weekday = new Intl.DateTimeFormat("en-US", {
    weekday: "short",
    timeZone: user?.timezone,
  });
  const lastSeven = Array.from({ length: 7 }, (_, i) => weekday.format(addDays(now, i - 6)));
  const routineTrend = weekly
    ? MOCK_ROUTINE_TREND.map((p, i) => ({
        label: lastSeven[i]!,
        value: p.value,
      }))
    : MONTHLY_ROUTINE.map((value, i) => ({ label: `Wk ${i + 1}`, value }));
  const taskTrend = weekly
    ? MOCK_TASK_TREND.map((p, i) => ({ label: lastSeven[i]!, value: p.value }))
    : MONTHLY_TASKS.map((value, i) => ({ label: `Wk ${i + 1}`, value }));
  const tasksTotal = taskTrend.reduce((sum, p) => sum + p.value, 0);

  const metrics = [
    {
      label: "Routine completion",
      value: weekly ? "84%" : "79%",
      note: weekly ? "+6% vs last week" : "+4% vs last month",
      positive: true,
    },
    { label: "Current streak", value: "9 days", note: "Since Dec 7" },
    { label: "Longest streak", value: "21 days", note: "Oct – Nov 2026" },
    {
      label: "Tasks completed",
      value: String(tasksTotal),
      note: weekly ? "Last 7 days" : "This month",
    },
  ];

  const statsByRoutine = store.routines.map((routine) => ({
    routine,
    rows: MOCK_ACTIVITY_STATS.flatMap((stat) => {
      const activity = store.activities.find(
        (a) => a.id === stat.activityId && a.routineId === routine.id,
      );
      return activity ? [{ stat, activity }] : [];
    }),
  }));

  return (
    <PageContainer>
      <PageHeader
        title="Statistics"
        description="Personal consistency and completion history."
        actions={
          <SegmentedTabs
            label="Statistics range"
            value={range}
            onChange={setRange}
            options={[
              {
                value: "weekly",
                label: "Weekly",
                icon: <CalendarDays className="size-4" aria-hidden />,
              },
              {
                value: "monthly",
                label: "Monthly",
                icon: <CalendarRange className="size-4" aria-hidden />,
              },
            ]}
          />
        }
      />

      <SampleDataNote>
        Sample data. Real statistics are calculated from your completion history once tracking is
        live.
      </SampleDataNote>

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {metrics.map((m) => (
          <Panel key={m.label} className="flex flex-col gap-1 p-4">
            <span className="text-label-sm text-on-surface-variant">{m.label}</span>
            <span className="text-headline-lg text-on-surface tabular-nums">{m.value}</span>
            <span
              className={cn(
                "font-mono text-mono-sm",
                m.positive ? "text-primary" : "text-on-surface-variant",
              )}
            >
              {m.note}
            </span>
          </Panel>
        ))}
      </div>

      <Panel className="flex flex-col gap-4 p-4 lg:p-6">
        <SectionHeading
          level="title"
          title="Monthly habit consistency"
          action={<HeatmapLegend />}
        />
        <MonthHeatmap
          levels={MOCK_MONTH_LEVELS}
          today={today.day}
          daysInMonth={today.daysInMonth}
          monthLabel={today.monthName}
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
            key={range}
            points={routineTrend}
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
                {tasksTotal} {weekly ? "in 7 days" : "this month"}
              </ChartHint>
            }
          />
          <LineTrend key={range} points={taskTrend} caption="Tasks completed by period" />
        </Panel>
      </div>

      <section aria-labelledby="analytics-heading" className="flex flex-col gap-3">
        <SectionHeading
          id="analytics-heading"
          title="Routine & activity analytics"
          badge={
            <Pill tone="accent" mono>
              Premium
            </Pill>
          }
          action={
            <button
              type="button"
              onClick={() => setUpgradeOpen(true)}
              className="inline-flex items-center gap-1 text-label-sm text-primary hover:underline"
            >
              <Lock className="size-3.5" aria-hidden /> Upgrade to unlock full history
            </button>
          }
        />
        <Panel className="overflow-x-auto">
          <table className="w-full min-w-[560px] text-left">
            <thead className="sr-only">
              <tr>
                <th scope="col">Activity</th>
                <th scope="col">Completion</th>
                <th scope="col">Streak</th>
                <th scope="col">Recent</th>
              </tr>
            </thead>
            <tbody>
              {statsByRoutine.map(({ routine, rows }) => (
                <Fragment key={routine.id}>
                  <tr className="border-b border-hairline bg-surface-container-low">
                    <th
                      scope="rowgroup"
                      colSpan={3}
                      className="px-4 py-2 text-title-sm text-on-surface"
                    >
                      {routine.name}
                    </th>
                    <td className="px-4 py-2 text-right font-mono text-mono-sm text-primary">
                      {Math.round(
                        rows.reduce((s, r) => s + r.stat.completion, 0) / Math.max(1, rows.length),
                      )}
                      % routine completion
                    </td>
                  </tr>
                  {rows.map(({ stat, activity }) => {
                    const target =
                      activity.recurrence.type === "weekly_target" ? activity.recurrence : null;
                    return (
                      <tr key={stat.activityId} className="border-b border-hairline last:border-0">
                        <th scope="row" className="px-4 py-3 font-normal">
                          <span className="flex items-center gap-3">
                            <ActivityIcon
                              name={activity.icon}
                              className="size-[18px] shrink-0 text-on-surface-variant"
                            />
                            <span className="text-body-md text-on-surface">
                              {activity.name} ·{" "}
                              {target
                                ? `${target.timesPerWeek}x/week`
                                : describeRecurrence(activity.recurrence)}
                            </span>
                          </span>
                        </th>
                        <td className="px-4 py-3 font-mono text-mono-sm text-on-surface">
                          {stat.completion}%
                        </td>
                        <td className="px-4 py-3 font-mono text-mono-sm text-on-surface-variant">
                          {target ? "3/4 wks hit" : `${stat.streak}d streak`}
                        </td>
                        <td className="px-4 py-3">
                          {target ? (
                            <span className="block text-right font-mono text-mono-sm text-on-surface-variant">
                              {activity.weekCompleted ?? 0}/{target.timesPerWeek} this week
                            </span>
                          ) : (
                            <HistoryDots history={stat.history} />
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </Fragment>
              ))}
            </tbody>
          </table>
        </Panel>
      </section>

      <UpgradeDialog
        open={upgradeOpen}
        onOpenChange={setUpgradeOpen}
        title="Unlock routine analytics"
        description="Premium adds routine-specific statistics and historical trends, calculated from every day you've tracked."
        benefits={["Activity completion history", "Weekly and monthly trends", "Multiple routines"]}
      />
    </PageContainer>
  );
}

function ChartHint({ children }: { children: React.ReactNode }) {
  return <span className="font-mono text-mono-sm text-on-surface-variant">{children}</span>;
}

/** Last 7 days, oldest first. Unscheduled days are hollow and dashed, never "missed". */
function HistoryDots({ history }: { history: (boolean | null)[] }) {
  return (
    <span className="flex items-center justify-end gap-1.5">
      {history.map((day, i) => {
        const label = day === null ? "Not scheduled" : day ? "Done" : "Missed";
        return (
          <span
            key={i}
            role="img"
            aria-label={label}
            title={label}
            className={cn(
              "size-2.5 rounded-full",
              day === null
                ? "border border-dashed border-outline-variant"
                : day
                  ? "bg-primary"
                  : "border-2 border-outline-variant",
            )}
          />
        );
      })}
    </span>
  );
}
