"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import { useHydrationSafe } from "@/lib/api/hydration";
import { todayKey } from "@/lib/api/keys";
import type { Activity, Entitlements, Page, Recurrence, Routine } from "@/lib/api/types";

export const routineKeys = {
  all: ["routines"] as const,
  list: (includeArchived: boolean) => ["routines", { includeArchived }] as const,
};
export const entitlementsKey = ["users", "me", "entitlements"] as const;

export function useRoutines(includeArchived: boolean) {
  return useHydrationSafe(
    useQuery({
      queryKey: routineKeys.list(includeArchived),
      queryFn: () =>
        api.get<Page<Routine>>(`/routines?limit=100&include_archived=${includeArchived}`),
      select: (page) => page.items,
    }),
  );
}

export function useEntitlements() {
  return useHydrationSafe(
    useQuery({
      queryKey: entitlementsKey,
      queryFn: () => api.get<Entitlements>("/users/me/entitlements"),
    }),
  );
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

type RoutineListCache = [readonly unknown[], Page<Routine> | undefined][];

const isRoutineList = {
  predicate: (q: { queryKey: readonly unknown[] }) =>
    q.queryKey[0] === "routines" && typeof q.queryKey[1] === "object",
};

/** Every routine/activity change refreshes routines and the plan usage numbers.
 *  `optimistic` rewrites the cached lists right away (used by reordering, so a second
 *  "Move up" starts from the new order rather than a stale one). */
function useRoutineMutation<TVars, TResult = unknown>(
  fn: (vars: TVars) => Promise<TResult>,
  optimistic?: (routines: Routine[], vars: TVars) => Routine[],
) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onMutate: async (vars: TVars): Promise<{ previous?: RoutineListCache }> => {
      if (!optimistic) return {};
      await queryClient.cancelQueries(isRoutineList);
      const previous = queryClient.getQueriesData<Page<Routine>>(isRoutineList);
      for (const [key, page] of previous) {
        if (page) queryClient.setQueryData(key, { ...page, items: optimistic(page.items, vars) });
      }
      return { previous };
    },
    onError: (_error, _vars, context) => {
      for (const [key, page] of context?.previous ?? []) queryClient.setQueryData(key, page);
    },
    onSettled: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: routineKeys.all }),
        queryClient.invalidateQueries({ queryKey: entitlementsKey }),
        queryClient.invalidateQueries({ queryKey: todayKey }),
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
    reorder: useRoutineMutation(
      (ids: string[]) => api.put<Routine[]>("/routines/order", { ids }),
      (routines, ids) => sortByIds(routines, ids),
    ),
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
    reorder: useRoutineMutation(
      ({ routineId, ids }: { routineId: string; ids: string[] }) =>
        api.put<Activity[]>(`/routines/${routineId}/activities/order`, { ids }),
      (routines, { routineId, ids }) =>
        routines.map((r) =>
          r.id === routineId ? { ...r, activities: sortByIds(r.activities, ids) } : r,
        ),
    ),
  };
}

/** Items listed in `ids` take that order; the rest (e.g. archived) keep theirs, after. */
function sortByIds<T extends { id: string }>(items: T[], ids: string[]): T[] {
  const rank = new Map(ids.map((id, index) => [id, index]));
  return [...items].sort((a, b) => (rank.get(a.id) ?? ids.length) - (rank.get(b.id) ?? ids.length));
}

/**
 * Development only: switch plan without billing (`PUT /users/me/plan`, 404 in
 * production). Everything plan-dependent is refetched.
 */
export function useSetPlan() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (plan: Entitlements["plan"]) => api.put<Entitlements>("/users/me/plan", { plan }),
    onSuccess: (entitlements) => {
      queryClient.setQueryData(entitlementsKey, entitlements);
      return queryClient.invalidateQueries({
        predicate: (query) => query.queryKey[0] !== "users",
      });
    },
  });
}

/**
 * Whether the development plan switch is offered: in development, and in production
 * builds only when NEXT_PUBLIC_PLAN_SWITCH=true (CI's end-to-end build). The deployed
 * app never sets it, and the production API refuses plan switches regardless.
 */
export const PLAN_SWITCH_AVAILABLE =
  process.env.NODE_ENV !== "production" || process.env.NEXT_PUBLIC_PLAN_SWITCH === "true";
