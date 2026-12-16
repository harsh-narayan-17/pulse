import type { ComponentProps } from "react";

import { cn } from "@/lib/utils";

const tones = {
  neutral: "bg-surface-container text-on-surface-variant",
  accent: "bg-secondary-container text-on-secondary-container",
  error: "bg-error-container text-on-error-container",
  warning: "bg-warning-container text-on-warning-container",
};

/** Small status chip. `mono` for counts/dates, otherwise a label. */
export function Pill({
  tone = "neutral",
  mono = false,
  round = false,
  className,
  ...props
}: ComponentProps<"span"> & {
  tone?: keyof typeof tones;
  mono?: boolean;
  round?: boolean;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center px-2 py-0.5 whitespace-nowrap",
        round ? "rounded-full" : "rounded",
        mono ? "font-mono text-mono-sm" : "text-label-sm",
        tones[tone],
        className,
      )}
      {...props}
    />
  );
}
