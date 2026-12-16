/**
 * Fetch wrapper for the Pulse API.
 *
 * - Always same-origin (`/api/v1/...`, proxied by Next.js), so HttpOnly session
 *   cookies are sent automatically and never touched by JavaScript.
 * - Errors become `ApiError` with the backend's envelope fields.
 * - On a 401 the client refreshes the session once and retries. Concurrent requests
 *   share a single refresh call: the backend treats re-use of a rotated refresh
 *   token as theft, so firing several refreshes at once must be avoided.
 */

export const API_BASE = "/api/v1";

export type ErrorDetails = unknown;

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details?: ErrorDetails,
    readonly requestId?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }

  get isUnauthorized() {
    return this.status === 401;
  }
}

type Json = Record<string, unknown> | unknown[];

export interface RequestOptions extends Omit<RequestInit, "body"> {
  body?: Json;
  /** Skip the refresh-and-retry dance (used by auth endpoints themselves). */
  skipRefresh?: boolean;
}

/** Paths whose 401 means "bad credentials", not "session expired". */
const NO_REFRESH_PATHS = ["/auth/login", "/auth/register", "/auth/refresh", "/auth/logout"];

let refreshInFlight: Promise<boolean> | null = null;

export function refreshSession(fetchImpl: typeof fetch = fetch): Promise<boolean> {
  refreshInFlight ??= fetchImpl(`${API_BASE}/auth/refresh`, {
    method: "POST",
    credentials: "same-origin",
  })
    .then((response) => response.ok)
    .catch(() => false)
    .finally(() => {
      refreshInFlight = null;
    });
  return refreshInFlight;
}

async function toApiError(response: Response): Promise<ApiError> {
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    // Non-JSON error (e.g. proxy/network failure page).
  }
  const error = (body as { error?: Record<string, unknown> } | null)?.error;
  if (error && typeof error.code === "string") {
    return new ApiError(
      response.status,
      error.code,
      typeof error.message === "string" ? error.message : "Request failed.",
      error.details,
      typeof error.request_id === "string" ? error.request_id : undefined,
    );
  }
  const message =
    response.status >= 500
      ? "Pulse is having trouble right now. Please try again."
      : "Request failed.";
  return new ApiError(response.status, "http_error", message);
}

export async function apiFetch<T = unknown>(
  path: string,
  { body, skipRefresh, headers, ...init }: RequestOptions = {},
  fetchImpl: typeof fetch = fetch,
): Promise<T> {
  const send = () =>
    fetchImpl(`${API_BASE}${path}`, {
      ...init,
      credentials: "same-origin",
      headers: {
        Accept: "application/json",
        ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
        ...headers,
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });

  let response: Response;
  try {
    response = await send();
  } catch {
    throw new ApiError(0, "network_error", "Can't reach Pulse. Check your connection.");
  }

  const mayRefresh = !skipRefresh && !NO_REFRESH_PATHS.some((p) => path.startsWith(p));
  if (response.status === 401 && mayRefresh && (await refreshSession(fetchImpl))) {
    response = await send();
  }

  if (!response.ok) throw await toApiError(response);
  if (response.status === 204 || response.status === 202) return undefined as T;
  const text = await response.text();
  return (text ? JSON.parse(text) : undefined) as T;
}

export const api = {
  get: <T>(path: string, options?: RequestOptions) =>
    apiFetch<T>(path, { ...options, method: "GET" }),
  post: <T>(path: string, body?: Json, options?: RequestOptions) =>
    apiFetch<T>(path, { ...options, method: "POST", body }),
  patch: <T>(path: string, body?: Json, options?: RequestOptions) =>
    apiFetch<T>(path, { ...options, method: "PATCH", body }),
  put: <T>(path: string, body?: Json, options?: RequestOptions) =>
    apiFetch<T>(path, { ...options, method: "PUT", body }),
  delete: <T>(path: string, options?: RequestOptions) =>
    apiFetch<T>(path, { ...options, method: "DELETE" }),
};

/** Map a 422 validation error onto form field names (`["body", "email"]` → "email"). */
export function fieldErrors(error: unknown): Record<string, string> {
  if (!(error instanceof ApiError) || error.code !== "validation_error") return {};
  const result: Record<string, string> = {};
  if (Array.isArray(error.details)) {
    for (const item of error.details as {
      loc?: unknown[];
      message?: string;
    }[]) {
      const field = item.loc?.at(-1);
      if (typeof field === "string" && item.message) result[field] = item.message;
    }
  }
  return result;
}
