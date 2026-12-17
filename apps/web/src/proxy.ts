import { NextResponse, type NextRequest } from "next/server";

// Where the FastAPI backend lives. The browser never calls it directly: /api/v1/* on
// the web origin is forwarded here, so session cookies stay first-party.
const API_URL = (process.env.API_URL ?? "http://localhost:8000").replace(/\/$/, "");
// Shared with the API (PROXY_SECRET there too). The API's own URL is public, so in
// production it only serves requests that carry this.
const PROXY_SECRET = process.env.PROXY_SECRET ?? "";

/**
 * Forwards an API call with proof that it came through the web app, and the caller's
 * address (set by the hosting platform, so it can't be forged) for rate limiting.
 * Any copies of these headers sent by the browser are dropped.
 */
function forwardToApi(request: NextRequest) {
  const headers = new Headers(request.headers);
  headers.delete("x-pulse-proxy");
  headers.delete("x-pulse-client-ip");
  if (PROXY_SECRET) {
    headers.set("x-pulse-proxy", PROXY_SECRET);
    const ip =
      request.headers.get("x-real-ip") ??
      request.headers.get("x-forwarded-for")?.split(",")[0]?.trim();
    if (ip) headers.set("x-pulse-client-ip", ip);
  }
  const { pathname, search } = request.nextUrl;
  return NextResponse.rewrite(new URL(`${API_URL}${pathname}${search}`), {
    request: { headers },
  });
}

/**
 * Route guard. It only checks whether a session *might* exist (the API's
 * `pulse_session` / `pulse_access` cookies); the API does the real authentication.
 * If it rejects a stale session, the failed refresh clears these cookies and the app
 * shell sends the user to sign-in, so the two redirects below can't loop.
 */
const SESSION_COOKIES = ["pulse_session", "pulse_access"];
const GUEST_ONLY = ["/login", "/signup"];

export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  if (pathname.startsWith("/api/v1/")) return forwardToApi(request);
  const hasSession = SESSION_COOKIES.some((name) => request.cookies.has(name));

  if (GUEST_ONLY.includes(pathname)) {
    return hasSession ? NextResponse.redirect(new URL("/today", request.url)) : NextResponse.next();
  }
  if (hasSession) return NextResponse.next();

  const login = new URL("/login", request.url);
  if (pathname !== "/") login.searchParams.set("next", pathname + search);
  return NextResponse.redirect(login);
}

export const config = {
  matcher: [
    "/api/v1/:path*",
    "/",
    "/login",
    "/signup",
    "/today/:path*",
    "/tasks/:path*",
    "/routines/:path*",
    "/statistics/:path*",
    "/settings/:path*",
  ],
};
