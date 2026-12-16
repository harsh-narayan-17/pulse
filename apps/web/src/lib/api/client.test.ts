import { describe, expect, it, vi } from "vitest";

import { ApiError, apiFetch, fieldErrors } from "./client";

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

describe("apiFetch", () => {
  it("refreshes an expired session once and retries", async () => {
    const fetchImpl = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(json(401, { error: { code: "token_invalid", message: "x" } }))
      .mockResolvedValueOnce(new Response(null, { status: 204 })) // /auth/refresh
      .mockResolvedValueOnce(json(200, { ok: true }));
    await expect(apiFetch("/today", {}, fetchImpl)).resolves.toEqual({ ok: true });
    expect(fetchImpl.mock.calls.map(([url]) => url)).toEqual([
      "/api/v1/today",
      "/api/v1/auth/refresh",
      "/api/v1/today",
    ]);
  });

  it("shares one refresh between concurrent requests", async () => {
    let refreshes = 0;
    const calls = new Map<string, number>();
    const fetchImpl = vi.fn<typeof fetch>(async (input) => {
      const url = String(input);
      if (url === "/api/v1/auth/refresh") {
        refreshes += 1;
        return new Response(null, { status: 204 });
      }
      // First call to each path is 401, the retry succeeds.
      calls.set(url, (calls.get(url) ?? 0) + 1);
      return calls.get(url) === 1
        ? json(401, { error: { code: "token_invalid", message: "x" } })
        : json(200, {});
    });
    await Promise.all([
      apiFetch("/today", {}, fetchImpl),
      apiFetch("/tasks", {}, fetchImpl),
      apiFetch("/routines", {}, fetchImpl),
    ]);
    // A rotated refresh token reused is treated as theft by the API.
    expect(refreshes).toBe(1);
  });

  it("doesn't refresh on a failed sign-in", async () => {
    const fetchImpl = vi
      .fn<typeof fetch>()
      .mockResolvedValue(json(401, { error: { code: "invalid_credentials", message: "Nope" } }));
    await expect(apiFetch("/auth/login", { method: "POST" }, fetchImpl)).rejects.toMatchObject({
      status: 401,
      code: "invalid_credentials",
    });
    expect(fetchImpl).toHaveBeenCalledTimes(1);
  });

  it("turns the error envelope into an ApiError", async () => {
    const fetchImpl = vi.fn<typeof fetch>().mockResolvedValue(
      json(409, {
        error: { code: "task_archived", message: "Archived", request_id: "abc", details: { a: 1 } },
      }),
    );
    const error = await apiFetch("/tasks/1", {}, fetchImpl).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 409,
      code: "task_archived",
      message: "Archived",
      requestId: "abc",
      details: { a: 1 },
    });
  });

  it("reports network failures and non-JSON server errors kindly", async () => {
    const offline = vi.fn<typeof fetch>().mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(apiFetch("/today", {}, offline)).rejects.toMatchObject({ code: "network_error" });
    const proxy = vi.fn<typeof fetch>().mockResolvedValue(new Response("<html>", { status: 502 }));
    await expect(apiFetch("/today", {}, proxy)).rejects.toMatchObject({
      status: 502,
      message: "Pulse is having trouble right now. Please try again.",
    });
  });

  it("sends JSON bodies with credentials on the same origin", async () => {
    const fetchImpl = vi.fn<typeof fetch>().mockResolvedValue(json(201, {}));
    await apiFetch("/tasks", { method: "POST", body: { title: "x" } }, fetchImpl);
    const [, init] = fetchImpl.mock.calls[0]!;
    expect(init).toMatchObject({
      method: "POST",
      credentials: "same-origin",
      body: '{"title":"x"}',
    });
    expect((init!.headers as Record<string, string>)["Content-Type"]).toBe("application/json");
  });
});

describe("fieldErrors", () => {
  it("maps validation errors onto field names", () => {
    const error = new ApiError(422, "validation_error", "Invalid", [
      { loc: ["body", "email"], message: "Not an email" },
      { loc: ["body", "password"], message: "Too short" },
    ]);
    expect(fieldErrors(error)).toEqual({ email: "Not an email", password: "Too short" });
    expect(fieldErrors(new ApiError(409, "email_taken", "Taken"))).toEqual({});
  });
});
