"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import type { Activity, Entitlements, Page, Recurrence, Routine } from "@/lib/api/types";

export const routineKeys = {
  all: ["routines"] as const,
  list: (includeArchived: boolean) => ["routines", { includeArchived }] as const,
};
export const entitlementsKey = ["users", "me", "entitlements"] as const;

export function useRoutines(includeArchived: boolean) {
  return useQuery({
    queryKey: routineKeys.list(includeArchived),
    queryFn: () =>
      api.get<Page<Routine>>(`/routines?limit=100&include_archived=${includeArchived}`),
    select: (page) => page.items,
  });
}

export function useEntitlements() {
  return useQuery({
    queryKey: entitlementsKey,
    queryFn: () => api.get<Entitlements>("/users/me/entitlements"),
  });
}

export interface RoutineInput {
  name: string;
  description?: string | null;
}

export interface ActivityInput {
  name: string;
  description?: string | null;
  icon?: string | null;
  recurrence: Recurrence;
  is_active?: boolean;
  routine_id?: string;
}

/** Every routine/activity change refreshes routines and the plan usage numbers. */
function useRoutineMutation<TVars, TResult = unknown>(fn: (vars: TVars) => Promise<TResult>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: routineKeys.all }),
        queryClient.invalidateQueries({ queryKey: entitlementsKey }),
      ]),
  });
}

export function useRoutineActions() {
  return {
    create: useRoutineMutation((input: RoutineInput) =>
      api.post<Routine>("/routines", { ...input }),
    ),
    update: useRoutineMutation(({ id, ...input }: Partial<RoutineInput> & { id: string }) =>
      api.patch<Routine>(`/routines/${id}`, input),
    ),
    archive: useRoutineMutation((id: string) => api.post<Routine>(`/routines/${id}/archive`)),
    restore: useRoutineMutation((id: string) => api.post<Routine>(`/routines/${id}/restore`)),
    remove: useRoutineMutation((id: string) => api.delete<void>(`/routines/${id}`)),
    reorder: useRoutineMutation((ids: string[]) => api.put<Routine[]>("/routines/order", { ids })),
  };
}

export function useActivityActions() {
  return {
    create: useRoutineMutation(({ routine_id, ...input }: ActivityInput & { routine_id: string }) =>
      api.post<Activity>(`/routines/${routine_id}/activities`, { ...input }),
    ),
    update: useRoutineMutation(({ id, ...input }: Partial<ActivityInput> & { id: string }) =>
      api.patch<Activity>(`/activities/${id}`, { ...input }),
    ),
    archive: useRoutineMutation((id: string) => api.post<Activity>(`/activities/${id}/archive`)),
    restore: useRoutineMutation((id: string) => api.post<Activity>(`/activities/${id}/restore`)),
    remove: useRoutineMutation((id: string) => api.delete<void>(`/activities/${id}`)),
    reorder: useRoutineMutation(({ routineId, ids }: { routineId: string; ids: string[] }) =>
      api.put<Activity[]>(`/routines/${routineId}/activities/order`, { ids }),
    ),
  };
}
