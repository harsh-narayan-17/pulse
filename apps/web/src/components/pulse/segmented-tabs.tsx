"use client";

import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export interface SegmentedOption<T extends string> {
  value: T;
  label: ReactNode;
  icon?: ReactNode;
}

/**
 * The Stitch segmented control (tabs-horizontal / tabs-with-icon). Renders as an ARIA
 * tablist; the caller renders the matching panel.
 */
export function SegmentedTabs<T extends string>({
  options,
  value,
  onChange,
  label,
  size = "lg",
}: {
  options: SegmentedOption<T>[];
  value: T;
  onChange: (value: T) => void;
  label: string;
  size?: "sm" | "lg";
}) {
  const move = (direction: 1 | -1) => {
    const index = options.findIndex((o) => o.value === value);
    const next = options[(index + direction + options.length) % options.length];
    if (next) onChange(next.value);
  };

  return (
    <div
      role="tablist"
      aria-label={label}
      className="inline-flex items-center gap-1 rounded border border-hairline bg-surface-container-low p-1"
      onKeyDown={(event) => {
        if (event.key === "ArrowRight") move(1);
        if (event.key === "ArrowLeft") move(-1);
      }}
    >
      {options.map((option) => {
        const selected = option.value === value;
        return (
          <button
            key={option.value}
            type="button"
            role="tab"
            aria-selected={selected}
            tabIndex={selected ? 0 : -1}
            onClick={() => onChange(option.value)}
            className={cn(
              "inline-flex items-center gap-1 rounded-sm border px-3 py-1.5 transition-colors duration-[120ms]",
              size === "lg" ? "text-label-lg" : "text-label-sm",
              selected
                ? "border-hairline bg-card text-on-surface dark:bg-surface-container-high"
                : "border-transparent text-on-surface-variant hover:text-on-surface",
            )}
          >
            {option.icon}
            {option.label}
          </button>
        );
      })}
    </div>
  );
}
