"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { api, ApiError } from "@/lib/api/client";
import { useHydrationSafe } from "@/lib/api/hydration";
import type { Page, Task, TaskBucket, TaskInput, TaskSort, TaskState } from "@/lib/api/types";

export interface TaskFilters {
  bucket?: TaskBucket;
  state?: TaskState;
  sort?: TaskSort;
}

export const taskKeys = {
  all: ["tasks"] as const,
  list: (filters: TaskFilters) => ["tasks", filters] as const,
};

/** Bucket and backlog come from the server; the client only groups by them. */
export function useTasks(filters: TaskFilters) {
  return useHydrationSafe(
    useQuery({
      queryKey: taskKeys.list(filters),
      queryFn: () => {
        const params = new URLSearchParams({ limit: "100" });
        for (const [key, value] of Object.entries(filters)) if (value) params.set(key, value);
        return api.get<Page<Task>>(`/tasks?${params}`);
      },
    }),
  );
}

function errorToast(error: unknown) {
  toast.error(
    error instanceof ApiError ? error.message : "Something went wrong. Please try again.",
  );
}

type ListSnapshot = [readonly unknown[], Page<Task> | undefined][];

export function useTaskActions() {
  const queryClient = useQueryClient();
  const refresh = () => queryClient.invalidateQueries({ queryKey: taskKeys.all });

  /** Apply `change` to every cached task list right away; roll back on error. */
  const optimistic = async (change: (items: Task[]) => Task[]): Promise<ListSnapshot> => {
    await queryClient.cancelQueries({ queryKey: taskKeys.all });
    const previous = queryClient.getQueriesData<Page<Task>>({ queryKey: taskKeys.all });
    for (const [key, page] of previous) {
      if (page) queryClient.setQueryData(key, { ...page, items: change(page.items) });
    }
    return previous;
  };
  const rollback = (previous?: ListSnapshot) => {
    for (const [key, page] of previous ?? []) queryClient.setQueryData(key, page);
  };

  const create = useMutation({
    mutationFn: (input: TaskInput & { title: string }) => api.post<Task>("/tasks", { ...input }),
    onError: errorToast,
    onSettled: refresh,
  });

  const update = useMutation({
    mutationFn: ({ id, ...input }: TaskInput & { id: string }) =>
      api.patch<Task>(`/tasks/${id}`, { ...input }),
    onError: errorToast,
    onSettled: refresh,
  });

  const toggle = useMutation({
    mutationFn: (task: Task) =>
      api.post<Task>(`/tasks/${task.id}/${task.status === "completed" ? "reopen" : "complete"}`),
    onMutate: async (task) => ({
      previous: await optimistic((items) =>
        items.map((t) =>
          t.id === task.id
            ? task.status === "completed"
              ? { ...t, status: "pending" as const, completed_at: null }
              : {
                  ...t,
                  status: "completed" as const,
                  completed_at: new Date().toISOString(),
                  is_backlog: false,
                  is_overdue: false,
                }
            : t,
        ),
      ),
    }),
    onError: (error, _task, context) => {
      rollback(context?.previous);
      errorToast(error);
    },
    onSettled: refresh,
  });

  const restore = useMutation({
    mutationFn: (id: string) => api.post<Task>(`/tasks/${id}/restore`),
    onError: errorToast,
    onSettled: refresh,
  });

  /** Archive with an Undo action: the task (and its history) is kept. */
  const archive = useMutation({
    mutationFn: (task: Task) => api.post<Task>(`/tasks/${task.id}/archive`),
    onMutate: async (task) => ({
      previous: await optimistic((items) => items.filter((t) => t.id !== task.id)),
    }),
    onSuccess: (_result, task) =>
      toast(`Removed “${task.title}”`, {
        action: { label: "Undo", onClick: () => restore.mutate(task.id) },
      }),
    onError: (error, _task, context) => {
      rollback(context?.previous);
      errorToast(error);
    },
    onSettled: refresh,
  });

  const reorder = useMutation({
    mutationFn: (ids: string[]) => api.put<Task[]>("/tasks/order", { ids }),
    onMutate: async (ids) => {
      const rank = new Map(ids.map((id, i) => [id, i]));
      return {
        previous: await optimistic((items) =>
          items.some((t) => rank.has(t.id))
            ? items
                .map((t, index) => ({ t, key: rank.get(t.id) ?? ids.length + index }))
                .sort((a, b) => a.key - b.key)
                .map(({ t }) => t)
            : items,
        ),
      };
    },
    onError: (error, _ids, context) => {
      rollback(context?.previous);
      errorToast(error);
    },
    onSettled: refresh,
  });

  return { create, update, toggle, archive, restore, reorder };
}
