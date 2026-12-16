"use client";

import { useState } from "react";

import { cn } from "@/lib/utils";

/**
 * Small single-series charts for the Statistics screen. Each has a hover/focus
 * tooltip per mark and a visually hidden table for assistive tech.
 */

export interface Point {
  /** Full label, used in tooltips and the screen-reader table. */
  label: string;
  /** Axis label. */
  short: string;
  /** null = nothing was expected, so there is no rate to show. */
  value: number | null;
}

function SrTable({ caption, points, unit }: { caption: string; points: Point[]; unit: string }) {
  return (
    <table className="sr-only">
      <caption>{caption}</caption>
      <thead>
        <tr>
          <th scope="col">Day</th>
          <th scope="col">{unit}</th>
        </tr>
      </thead>
      <tbody>
        {points.map((p) => (
          <tr key={p.label}>
            <th scope="row">{p.label}</th>
            <td>{p.value ?? "No data"}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Tip({
  children,
  className,
  style,
}: {
  children: React.ReactNode;
  className?: string;
  style?: React.CSSProperties;
}) {
  return (
    <span
      role="presentation"
      style={style}
      className={cn(
        "pointer-events-none absolute z-10 -translate-x-1/2 rounded border border-hairline bg-card px-2 py-1 font-mono text-mono-sm whitespace-nowrap text-on-surface shadow-sm",
        className,
      )}
    >
      {children}
    </span>
  );
}

/** Vertical bars, 0–100%. */
export function BarTrend({
  points,
  caption,
  partialLast = false,
}: {
  points: Point[];
  caption: string;
  /** The last period is still in progress: draw it lighter. */
  partialLast?: boolean;
}) {
  const [active, setActive] = useState<number | null>(null);
  return (
    <figure className="flex flex-col gap-2">
      <div className="relative h-36" aria-hidden onMouseLeave={() => setActive(null)}>
        {[0].map((tick) => (
          <div
            key={tick}
            className="absolute inset-x-0 border-t border-hairline"
            style={{ bottom: `${tick}%` }}
          />
        ))}
        <div className="absolute inset-0 flex items-end gap-2 sm:gap-3">
          {points.map((p, i) => (
            <div
              key={p.label}
              className="relative flex h-full flex-1 items-end justify-center"
              onMouseEnter={() => setActive(i)}
            >
              <div
                className={cn(
                  "relative w-full max-w-14 rounded-t-[4px] transition-opacity duration-[120ms]",
                  p.value === null
                    ? "border border-dashed border-outline-variant bg-transparent"
                    : partialLast && i === points.length - 1
                      ? "bg-heatmap-2"
                      : "bg-primary",
                  active !== null && active !== i && "opacity-50",
                )}
                style={{ height: p.value === null ? "2px" : `${Math.max(p.value, 2)}%` }}
              >
                {active === i && (
                  <Tip className="bottom-full left-1/2 mb-1">
                    {p.label} ·{" "}
                    {p.value === null
                      ? "nothing scheduled"
                      : `${p.value}%${partialLast && i === points.length - 1 ? " so far" : ""}`}
                  </Tip>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
      <div className="flex gap-2 sm:gap-3" aria-hidden>
        {points.map((p) => (
          <span
            key={p.label}
            className="flex-1 text-center font-mono text-mono-sm text-on-surface-variant"
          >
            {p.short}
          </span>
        ))}
      </div>
      <SrTable caption={caption} points={points} unit="Completion %" />
    </figure>
  );
}

/** Line with point markers; y from 0 to the max (rounded up). */
export function LineTrend({ points, caption }: { points: Point[]; caption: string }) {
  const [active, setActive] = useState<number | null>(null);
  const values = points.map((p) => p.value ?? 0);
  const max = Math.max(1, ...values);
  const top = Math.ceil(max / 2) * 2;
  const W = 300;
  const H = 120;
  const PAD = 8;
  const x = (i: number) => PAD + (i * (W - PAD * 2)) / Math.max(1, points.length - 1);
  const y = (v: number) => H - PAD - (v / top) * (H - PAD * 2);
  const path = values.map((v, i) => `${i ? "L" : "M"}${x(i)},${y(v)}`).join(" ");

  return (
    <figure className="flex flex-col gap-2">
      <div className="relative h-36" onMouseLeave={() => setActive(null)}>
        <svg
          viewBox={`0 0 ${W} ${H}`}
          preserveAspectRatio="none"
          className="size-full overflow-visible"
          aria-hidden
        >
          {[0, 0.5, 1].map((t) => (
            <line
              key={t}
              x1={0}
              x2={W}
              y1={y(top * t)}
              y2={y(top * t)}
              className="stroke-hairline"
              strokeDasharray="3 3"
              vectorEffect="non-scaling-stroke"
            />
          ))}
          {active !== null && (
            <line
              x1={x(active)}
              x2={x(active)}
              y1={PAD}
              y2={H - PAD}
              className="stroke-outline-variant"
              vectorEffect="non-scaling-stroke"
            />
          )}
          <path
            d={path}
            fill="none"
            className="stroke-primary"
            strokeWidth={2}
            strokeLinejoin="round"
            strokeLinecap="round"
            vectorEffect="non-scaling-stroke"
          />
        </svg>
        {/* Markers and hit targets in HTML so they stay round at any aspect ratio. */}
        <div className="absolute inset-0 flex" aria-hidden>
          {points.map((p, i) => (
            <div key={p.label} className="relative flex-1" onMouseEnter={() => setActive(i)} />
          ))}
        </div>
        {points.map((p, i) => (
          <span
            key={p.label}
            aria-hidden
            className={cn(
              "pointer-events-none absolute size-2 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-card bg-primary",
              active === i && "size-2.5",
            )}
            style={{
              left: `${(x(i) / W) * 100}%`,
              top: `${(y(values[i]!) / H) * 100}%`,
            }}
          />
        ))}
        {active !== null && (
          <Tip
            className="-translate-y-full"
            style={{
              left: `${(x(active) / W) * 100}%`,
              top: `calc(${(y(values[active]!) / H) * 100}% - 8px)`,
            }}
          >
            {points[active]!.label} · {values[active]} done
          </Tip>
        )}
      </div>
      <div className="flex justify-between" aria-hidden>
        {points.map((p) => (
          <span
            key={p.label}
            className="min-w-6 text-center font-mono text-mono-sm text-on-surface-variant"
          >
            {p.short}
          </span>
        ))}
      </div>
      <SrTable caption={caption} points={points} unit="Tasks completed" />
    </figure>
  );
}

const HEAT = ["bg-heatmap-0", "bg-heatmap-1", "bg-heatmap-2", "bg-heatmap-3", "bg-heatmap-4"];

/** Legend swatches, Less → More. */
export function HeatmapLegend() {
  return (
    <div
      className="flex items-center gap-1.5 font-mono text-mono-sm text-on-surface-variant"
      aria-hidden
    >
      Less
      {HEAT.map((c) => (
        <span key={c} className={cn("size-2.5 rounded-full", c)} />
      ))}
      More
    </div>
  );
}

export interface HeatDay {
  /** Day of month, 1-based. */
  day: number;
  /** 0-4; null = nothing was expected that day. */
  level: number | null;
  completed: number;
  expected: number;
}

/**
 * Month-to-date consistency: one cell per day of the month, labelled with the day
 * number. Days with nothing scheduled are outlined, never shown as failures.
 */
export function MonthHeatmap({
  days,
  today,
  monthLabel,
}: {
  days: HeatDay[];
  /** Day of month, 1-based. */
  today: number;
  monthLabel: string;
}) {
  return (
    <ol
      aria-label={`Routine completion by day, ${monthLabel}`}
      className="grid grid-cols-7 gap-2 sm:grid-cols-10"
    >
      {days.map(({ day, level, completed, expected }) => {
        const future = day > today;
        const label = future
          ? `${monthLabel} ${day}: upcoming`
          : level === null
            ? `${monthLabel} ${day}: nothing scheduled`
            : `${monthLabel} ${day}: ${completed} of ${expected} routine activities completed`;
        return (
          <li
            key={day}
            title={label}
            aria-label={label}
            className={cn(
              "flex h-8 items-center justify-center rounded-sm font-mono text-mono-sm",
              future
                ? "bg-surface-container text-on-surface-variant/60"
                : level === null
                  ? "border border-dashed border-outline-variant text-on-surface-variant"
                  : HEAT[level],
              !future &&
                level !== null &&
                (level >= 3 ? "text-on-primary dark:text-surface" : "text-on-surface"),
              day === today && "ring-2 ring-primary ring-offset-2 ring-offset-card",
            )}
          >
            {day}
          </li>
        );
      })}
    </ol>
  );
}
