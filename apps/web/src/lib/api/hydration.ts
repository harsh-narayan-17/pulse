"use client";

import type { UseQueryResult } from "@tanstack/react-query";
import { useSyncExternalStore } from "react";

const noopSubscribe = () => () => {};

/** False on the server and during hydration; true once the page has hydrated. */
export function useHydrated(): boolean {
  return useSyncExternalStore(
    noopSubscribe,
    () => true,
    () => false,
  );
}

/**
 * Make a query render exactly like the server did until hydration is done.
 *
 * The server always renders loading states. If a shared query (e.g. the current user,
 * fetched by the app shell) resolves before a later part of the page hydrates, that
 * part would render real data on its first client pass and mismatch the server HTML.
 * Wrapping the query hook in this keeps the first pass in the loading state; the data
 * shows on the very next render.
 */
export function useHydrationSafe<TData, TError>(
  query: UseQueryResult<TData, TError>,
): UseQueryResult<TData, TError> {
  const hydrated = useHydrated();
  if (hydrated) return query;
  return {
    ...query,
    data: undefined,
    error: null,
    status: "pending",
    isPending: true,
    isLoading: true,
    isSuccess: false,
    isError: false,
    isLoadingError: false,
    isRefetchError: false,
    isPlaceholderData: false,
  } as UseQueryResult<TData, TError>;
}
