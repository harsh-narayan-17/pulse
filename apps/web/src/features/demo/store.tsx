"use client";

import { createContext, type ReactNode, useContext, useMemo, useState } from "react";

import { MOCK_ACTIVITIES, MOCK_ROUTINES, MOCK_TASKS } from "./mock-data";
import type { Activity, Priority, Routine, Task, TaskBucket } from "./types";

/**
 * In-memory sample data for the screens not yet on the API: tasks (Phase 6) and the
 * statistics view (Phase 8). Changes survive navigation but not a reload.
 */
interface DemoStore {
  routines: Routine[];
  activities: Activity[];
  tasks: Task[];
  addTask: (input: {
    title: string;
    description?: string;
    bucket: TaskBucket;
    time?: string;
    priority?: Priority;
  }) => void;
  toggleTask: (id: string) => void;
  deleteTask: (id: string) => void;
  moveTask: (id: string, bucket: TaskBucket) => void;
  reorderTask: (id: string, direction: -1 | 1) => void;
}

const DemoContext = createContext<DemoStore | null>(null);

let counter = 0;
const newId = (prefix: string) => `${prefix}-new-${++counter}`;

export function DemoStoreProvider({ children }: { children: ReactNode }) {
  const [routines] = useState(MOCK_ROUTINES);
  const [activities] = useState(MOCK_ACTIVITIES);
  const [tasks, setTasks] = useState(MOCK_TASKS);

  const store = useMemo<DemoStore>(
    () => ({
      routines,
      activities,
      tasks,
      addTask: ({ title, description, bucket, time, priority = "normal" }) =>
        setTasks((rows) => [
          ...rows,
          {
            id: newId("t"),
            title,
            description,
            bucket,
            time,
            priority,
            done: false,
          },
        ]),
      toggleTask: (id) =>
        setTasks((rows) => rows.map((t) => (t.id === id ? { ...t, done: !t.done } : t))),
      deleteTask: (id) => setTasks((rows) => rows.filter((t) => t.id !== id)),
      moveTask: (id, bucket) =>
        setTasks((rows) =>
          rows.map((t) =>
            t.id === id ? { ...t, bucket, backlogFrom: undefined, done: false } : t,
          ),
        ),
      reorderTask: (id, direction) =>
        setTasks((rows) => {
          const task = rows.find((t) => t.id === id);
          if (!task) return rows;
          const peers = rows.filter((t) => t.bucket === task.bucket && !t.backlogFrom);
          const index = peers.indexOf(task);
          const swap = peers[index + direction];
          if (!swap) return rows;
          const a = rows.indexOf(task);
          const b = rows.indexOf(swap);
          const next = [...rows];
          next[a] = swap;
          next[b] = task;
          return next;
        }),
    }),
    [routines, activities, tasks],
  );

  return <DemoContext.Provider value={store}>{children}</DemoContext.Provider>;
}

export function useDemoStore() {
  const store = useContext(DemoContext);
  if (!store) throw new Error("useDemoStore must be used inside DemoStoreProvider");
  return store;
}
