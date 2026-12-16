import type { Metadata } from "next";
import { Suspense } from "react";

import { ListSkeleton } from "@/components/pulse/states";
import { StatisticsView } from "@/features/statistics/statistics-view";

export const metadata: Metadata = { title: "Statistics" };

// The view reads the current date while rendering, so it streams in behind a
// deterministic fallback instead of being frozen into the prerender.
export default function StatisticsPage() {
  return (
    <Suspense fallback={<ListSkeleton className="mx-auto mt-8 max-w-4xl" />}>
      <StatisticsView />
    </Suspense>
  );
}
