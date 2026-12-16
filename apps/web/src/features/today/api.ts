"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { api, ApiError } from "@/lib/api/client";
import { useHydrationSafe } from "@/lib/api/hydration";
import { todayKey } from "@/lib/api/keys";
import type { AgendaItem, Occurrence, Today } from "@/lib/api/types";

export { todayKey };

/** The whole Today screen in one request. Mutations elsewhere invalidate it. */
export function useToday() {
  return useHydrationSafe(
    useQuery({
      queryKey: todayKey,
      queryFn: () => api.get<Today>("/today"),
    }),
  );
}

/** What clicking an activity's check does. All period logic stays on the server; this
 *  only decides which endpoint to call from the state the server returned. */
export type CheckAction =
  { kind: "complete" } | { kind: "reopen"; date: string } | { kind: "none"; reason: string };

export function checkAction(item: AgendaItem, today: string): CheckAction {
  const o = item.occurrence;
  if (o.completed_on_date) return { kind: "reopen", date: today };
  if (o.status === "completed") {
    // Done earlier in the week/month: a single completion can be undone from here.
    return o.target_count === 1 && o.completion_dates.length === 1
      ? { kind: "reopen", date: o.completion_dates[0]! }
      : { kind: "none", reason: "Target reached for this week" };
  }
  return { kind: "complete" };
}

function applyOccurrence(day: Today, next: Occurrence): Today {
  let completedDelta = 0;
  const routines = day.routines.map((routine) => ({
    ...routine,
    items: routine.items.map((item) => {
      if (item.activity.id !== next.activity_id) return item;
      completedDelta =
        Number(next.status === "completed") - Number(item.occurrence.status === "completed");
      // Keep `date` as today even when a past completion was undone.
      return {
        ...item,
        occurrence: {
          ...next,
          date: item.occurrence.date,
          completed_on_date: next.completion_dates.includes(item.occurrence.date),
        },
      };
    }),
  }));
  const summary = day.summary.routines;
  return {
    ...day,
    routines,
    summary: {
      ...day.summary,
      routines: { ...summary, completed: summary.completed + completedDelta },
    },
  };
}

/** Optimistic guess of the next state, replaced by the server's answer. */
function predict(item: AgendaItem, action: CheckAction, today: string): Occurrence {
  const o = item.occurrence;
  const dates =
    action.kind === "complete"
      ? [...o.completion_dates, today].sort()
      : action.kind === "reopen"
        ? o.completion_dates.filter((d) => d !== action.date)
        : o.completion_dates;
  const done = dates.length >= o.target_count;
  return {
    ...o,
    completion_dates: dates,
    completed_count: dates.length,
    completed_on_date: dates.includes(today),
    status: done ? "completed" : "pending",
  };
}

export function useToggleActivity() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ item, action }: { item: AgendaItem; action: CheckAction; today: string }) => {
      const path = `/activities/${item.activity.id}`;
      if (action.kind === "complete") return api.post<Occurrence>(`${path}/complete`);
      if (action.kind === "reopen") {
        return api.post<Occurrence>(`${path}/reopen`, { date: action.date });
      }
      return Promise.resolve(item.occurrence);
    },
    onMutate: async ({ item, action, today }) => {
      await queryClient.cancelQueries({ queryKey: todayKey });
      const previous = queryClient.getQueryData<Today>(todayKey);
      if (previous) {
        queryClient.setQueryData(todayKey, applyOccurrence(previous, predict(item, action, today)));
      }
      return { previous };
    },
    onSuccess: (occurrence) => {
      queryClient.setQueryData<Today>(todayKey, (day) =>
        day ? applyOccurrence(day, occurrence) : day,
      );
    },
    onError: (error, _vars, context) => {
      if (context?.previous) queryClient.setQueryData(todayKey, context.previous);
      toast.error(error instanceof ApiError ? error.message : "Couldn't update. Please try again.");
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: todayKey }),
  });
}
