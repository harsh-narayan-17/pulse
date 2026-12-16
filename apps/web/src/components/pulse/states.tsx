import { CircleAlert, RotateCcw } from "lucide-react";
import type { ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { cn } from "@/lib/utils";

/** Placeholder rows shaped like a list panel while data loads. */
export function ListSkeleton({ rows = 4, className }: { rows?: number; className?: string }) {
  return (
    <div
      aria-busy="true"
      aria-label="Loading"
      className={cn(
        "divide-y divide-hairline rounded-lg border border-hairline bg-card",
        className,
      )}
    >
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="flex items-center gap-3 px-4 py-3">
          <Skeleton className="size-5 rounded-full" />
          <div className="flex flex-1 flex-col gap-1.5">
            <Skeleton className="h-3.5 w-2/5" />
            <Skeleton className="h-3 w-1/4" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className,
}: {
  icon?: ReactNode;
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center gap-2 rounded-lg border border-dashed border-hairline px-6 py-10 text-center",
        className,
      )}
    >
      {icon && (
        <span className="mb-1 flex size-9 items-center justify-center rounded bg-surface-container-low text-on-surface-variant [&_svg]:size-[18px]">
          {icon}
        </span>
      )}
      <p className="text-title-sm text-on-surface">{title}</p>
      {description && (
        <p className="max-w-xs text-body-sm text-on-surface-variant">{description}</p>
      )}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

export function ErrorState({
  message = "Something went wrong while loading this.",
  onRetry,
  className,
}: {
  message?: ReactNode;
  onRetry?: () => void;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-col items-center gap-2 rounded-lg border border-hairline bg-card px-6 py-10 text-center",
        className,
      )}
    >
      <CircleAlert className="size-5 text-error" aria-hidden />
      <p className="text-body-md text-on-surface">{message}</p>
      {onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry} className="mt-1">
          <RotateCcw /> Try again
        </Button>
      )}
    </div>
  );
}
