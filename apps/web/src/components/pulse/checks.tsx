"use client";

import { Check } from "lucide-react";
import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

/**
 * Routines use a circular ring; one-time tasks use a rounded square. The design system
 * keeps the two visually distinct.
 */
export function RoutineRing({ checked, className }: { checked: boolean; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        "flex size-5 shrink-0 items-center justify-center rounded-full transition-colors duration-[120ms]",
        checked
          ? "bg-primary text-on-primary"
          : "border-2 border-outline-variant group-hover:border-primary",
        className,
      )}
    >
      {checked && <Check className="size-3.5" strokeWidth={3} />}
    </span>
  );
}

export function TaskCheckbox({
  checked,
  onCheckedChange,
  tone = "default",
  className,
  ...props
}: Omit<ComponentProps<"button">, "onChange"> & {
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
  tone?: "default" | "error";
}) {
  return (
    <button
      type="button"
      role="checkbox"
      aria-checked={checked}
      onClick={() => onCheckedChange(!checked)}
      className={cn(
        "flex size-4 shrink-0 items-center justify-center rounded-sm border transition-colors duration-[120ms] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary",
        checked
          ? "border-primary bg-primary text-on-primary"
          : cn(
              "bg-card hover:border-primary",
              tone === "error" ? "border-error" : "border-outline-variant",
            ),
        className,
      )}
      {...props}
    >
      {checked && <Check className="size-3" strokeWidth={3.5} />}
    </button>
  );
}
