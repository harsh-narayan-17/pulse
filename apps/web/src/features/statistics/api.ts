"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import { useHydrationSafe } from "@/lib/api/hydration";
import type { Statistics, StatsRange, StatsSummary } from "@/lib/api/types";

export const statisticsKeys = {
  all: ["statistics"] as const,
  summary: ["statistics", "summary"] as const,
  full: (range: StatsRange) => ["statistics", range] as const,
};

/** Every plan: this week so far. */
export function useStatsSummary(enabled = true) {
  return useHydrationSafe(
    useQuery({
      queryKey: statisticsKeys.summary,
      queryFn: () => api.get<StatsSummary>("/statistics/summary"),
      enabled,
    }),
  );
}

/** Premium only; the server answers 403 `premium_required` otherwise. */
export function useStatistics(range: StatsRange, enabled = true) {
  return useHydrationSafe(
    useQuery({
      queryKey: statisticsKeys.full(range),
      queryFn: () => api.get<Statistics>(`/statistics?range=${range}`),
      enabled,
    }),
  );
}
