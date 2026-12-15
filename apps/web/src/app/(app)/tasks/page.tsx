import type { Metadata } from "next";
import { Suspense } from "react";

import { ListSkeleton } from "@/components/pulse/states";
import { TasksView } from "@/features/tasks/tasks-view";

export const metadata: Metadata = { title: "Tasks" };

export default function TasksPage() {
  return (
    <Suspense fallback={<ListSkeleton className="mx-auto mt-8 max-w-4xl" />}>
      <TasksView />
    </Suspense>
  );
}
