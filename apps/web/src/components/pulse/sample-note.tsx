import type { ReactNode } from "react";

/** Marks a screen (or part of one) that still shows sample data. */
export function SampleDataNote({ children }: { children: ReactNode }) {
  return (
    <p className="-mt-4 rounded border border-dashed border-hairline px-3 py-2 text-body-sm text-on-surface-variant">
      {children}
    </p>
  );
}
