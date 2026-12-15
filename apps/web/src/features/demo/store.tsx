"use client";

import { createContext, type ReactNode, useContext, useMemo, useState } from "react";

import { MOCK_ACTIVITIES, MOCK_ROUTINES, MOCK_TASKS, MOCK_TODAY } from "./mock-data";
import type { Activity, Priority, Routine, Task, TaskBucket, TodayActivity } from "./types";

/**
 * In-memory workspace so the Phase 3 screens are fully interactive. Changes survive
 * navigation but not a reload. Replaced by TanStack Query + the API in Phases 4–5.
 */
interface DemoStore {
  routines: Routine[];
  activities: Activity[];
  today: TodayActivity[];
  tasks: Task[];
  renameRoutine: (id: string, name: string, description?: string) => void;
  toggleActivity: (activityId: string) => void;
  addActivity: (input: Omit<Activity, "id">) => void;
  updateActivity: (id: string, patch: Partial<Omit<Activity, "id">>) => void;
  archiveActivity: (id: string) => void;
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
  const [routines, setRoutines] = useState(MOCK_ROUTINES);
  const [activities, setActivities] = useState(MOCK_ACTIVITIES);
  const [today, setToday] = useState(MOCK_TODAY);
  const [tasks, setTasks] = useState(MOCK_TASKS);

  const store = useMemo<DemoStore>(
    () => ({
      routines,
      activities,
      today,
      tasks,
      renameRoutine: (id, name, description) =>
        setRoutines((rows) => rows.map((r) => (r.id === id ? { ...r, name, description } : r))),
      toggleActivity: (activityId) =>
        setToday((rows) =>
          rows.map((r) => (r.activityId === activityId ? { ...r, done: !r.done } : r)),
        ),
      addActivity: (input) => {
        const id = newId("a");
        setActivities((rows) => [...rows, { ...input, id }]);
        if (input.active)
          setToday((rows) => [...rows, { activityId: id, done: false, tag: "Daily" }]);
      },
      updateActivity: (id, patch) =>
        setActivities((rows) => rows.map((a) => (a.id === id ? { ...a, ...patch } : a))),
      archiveActivity: (id) => {
        setActivities((rows) => rows.filter((a) => a.id !== id));
        setToday((rows) => rows.filter((r) => r.activityId !== id));
      },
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
    [routines, activities, today, tasks],
  );

  return <DemoContext.Provider value={store}>{children}</DemoContext.Provider>;
}

export function useDemoStore() {
  const store = useContext(DemoContext);
  if (!store) throw new Error("useDemoStore must be used inside DemoStoreProvider");
  return store;
}
