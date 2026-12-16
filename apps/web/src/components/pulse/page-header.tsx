import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export function PageHeader({
  title,
  eyebrow,
  description,
  actions,
  align = "end",
}: {
  title: ReactNode;
  eyebrow?: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  align?: "end" | "center";
}) {
  return (
    <div
      className={cn(
        "flex flex-col justify-between gap-4 sm:flex-row",
        align === "end" ? "sm:items-end" : "sm:items-center",
      )}
    >
      <div className="flex flex-col gap-1">
        {eyebrow && (
          <span className="font-mono text-mono-sm tracking-wider text-on-surface-variant uppercase">
            {eyebrow}
          </span>
        )}
        <h1 className="text-display-lg-mobile text-balance text-on-surface lg:text-display-lg">
          {title}
        </h1>
        {description && <p className="text-body-sm text-on-surface-variant">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
