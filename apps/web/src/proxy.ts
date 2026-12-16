import { NextResponse, type NextRequest } from "next/server";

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
