import type { ComponentProps, ReactNode } from "react";

import { cn } from "@/lib/utils";

/** White working surface with a hairline border, the Stitch list/card container. */
export function Panel({ className, ...props }: ComponentProps<"div">) {
  return <div className={cn("rounded-lg border border-hairline bg-card", className)} {...props} />;
}

/** Panel whose children are list rows separated by hairlines. */
export function ListPanel({ className, ...props }: ComponentProps<"ul">) {
  return (
    <ul
      className={cn(
        "divide-y divide-hairline rounded-lg border border-hairline bg-card",
        className,
      )}
      {...props}
    />
  );
}

export function SectionHeading({
  title,
  badge,
  hint,
  action,
  level = "headline",
  tone = "default",
  id,
}: {
  title: ReactNode;
  badge?: ReactNode;
  hint?: ReactNode;
  action?: ReactNode;
  level?: "headline" | "title";
  tone?: "default" | "error";
  id?: string;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2">
      <div className="flex min-w-0 items-center gap-2">
        {tone === "error" && <span className="size-2 shrink-0 rounded-full bg-error" aria-hidden />}
        <h2
          id={id}
          className={cn(
            level === "headline" ? "text-headline-md" : "text-title-sm",
            tone === "error" ? "text-error" : "text-on-surface",
          )}
        >
          {title}
        </h2>
        {badge}
        {hint && <span className="text-label-sm text-on-surface-variant">{hint}</span>}
      </div>
      {action}
    </div>
  );
}
