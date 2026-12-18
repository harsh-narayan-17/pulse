# Pulse V1: QA and security report (Phase 10)

Date: 17 Dec 2026. Scope: everything built in Phases 0–9: auth, profile, routines, activities, the recurrence engine, routine execution, tasks, Today, statistics, plans, and account settings.

## Result

| Exit criterion (PRD Phase 10) | Status | Evidence |
| --- | --- | --- |
| Critical flows pass end to end | ✅ | 34/34 Playwright tests pass, desktop and mobile (390 px) projects |
| No cross-user data leakage | ✅ | Route-by-route sweep plus snapshot comparison (below) |
| No major security issues | ✅ | Findings below fixed; 0 known vulnerable dependencies |
| No known date-boundary bugs | ✅ | Daylight-saving, extreme-timezone, new-year, leap-year and exact-deadline tests |
| No broken mobile layout | ✅ | 30 screen checks plus visual review; 1 layout bug found and fixed |

## Test inventory

| Suite | Count | Notes |
| --- | --- | --- |
| API (pytest, real Postgres) | 358 | was 337 before this phase |
| Web unit (Vitest, new) | 33 | API client, dates, recurrence labels, Today check logic, task scheduling |
| End to end (Playwright) | 34 | 17 flows × desktop and mobile |

New in this phase:

- `tests/security/test_access_sweep.py`: reads every route from the OpenAPI schema, so new routes are covered automatically.
  1. Every route outside the public allow-list returns 401 when signed out.
  2. A second user calls every route that takes a routine, activity or task id, plus the reorder endpoints, using the first user's ids. Every call gets 404 (or 422 for a foreign id inside a reorder list). The victim's routine, activities, task, task events and Today view are then compared with a snapshot taken beforehand and must be identical. Lists and statistics never contain the victim's data.
  3. Checked by temporarily removing the ownership check from `get_task`: the sweep failed and named the route.
- `tests/security/test_concurrency.py`:
  - 8 simultaneous completions of one task record exactly 1 completion event.
  - 8 simultaneous plan switches leave at most one current subscription.
  - Checked by temporarily removing the plan switch's row lock: the test fails with `IntegrityError`.
- `tests/security/test_headers.py`: checks the security headers and `Cache-Control: no-store`.
- `tests/boundaries/test_date_boundaries.py`:
  - A deadline in the skipped spring-forward hour resolves to 03:30.
  - A deadline in the repeated fall-back hour uses the first occurrence.
  - On the 25-hour day, the day still rolls over at local midnight.
  - UTC+14 and UTC−11 users see different "today"s, and new tasks follow them.
  - Overdue starts exactly at the due second; backlog starts at the next local midnight.
  - A flexible weekly goal spans the new year (week of 28 Dec–3 Jan).
  - A monthly period ends on 29 Feb in a leap year.
- `tests/performance/test_query_counts.py`: N+1 guard (see Performance).
- `tests/auth/test_security_controls.py`: production refuses wildcard or http CORS origins and insecure cookies.

## Security review

### Checked and in place

- **Authentication**
  - The access token lives in an HttpOnly, SameSite=Lax cookie and is short-lived.
  - The refresh token is rotated on every use, and reuse of an old token revokes the whole session.
  - Logout and log-out-everywhere take effect immediately.
  - Tampered, expired or foreign tokens are rejected.
  - Passwords are hashed with Argon2, with an automatic upgrade when hashing parameters change.
  - A failed sign-in doesn't reveal whether the email exists.
- **Authorization**: every query that loads a resource is scoped by `user_id` through `get_owned_or_404`. Someone else's id returns 404 rather than 403, so ids can't be probed.
- **CSRF**: state-changing requests from an untrusted `Origin` are refused. CORS uses an explicit origin list with credentials.
- **Rate limits** cover login (per account), registration (per IP), password reset, password change and account deletion. Client IP is taken only from trusted proxy hops.
- **Input**: request bodies reject unknown fields and strings are trimmed. All SQL goes through SQLAlchemy with bound parameters; the only raw `text()` uses are constant strings (health check, index predicates).
- **Errors**: unhandled errors return a generic 500 with a request id; there are no stack traces in responses.
- **Secrets**:
  - Production refuses to start with the development JWT secret.
  - No `.env` files are tracked (only `.env.example`, which holds placeholder values).
  - The dev-only plan switch returns 404 in production.
- **Account deletion** cascades to every table through foreign keys, and is covered by the Phase 9 tests.
- **Dependencies**: `pnpm audit --prod` and `pip-audit` on the locked API dependencies both report no known vulnerabilities.

### Fixed in this phase

| Finding | Severity | Fix |
| --- | --- | --- |
| API responses had no security headers, and per-user JSON could be cached | Medium | Every response now sends `nosniff`, `X-Frame-Options: DENY`, a CSP of `default-src 'none'; frame-ancestors 'none'` and `Referrer-Policy: no-referrer`. `/api/*` responses also send `Cache-Control: no-store`. The API docs pages skip the CSP so they still load. |
| Web pages could be framed (clickjacking) and advertised `X-Powered-By: Next.js` | Medium | `next.config.ts` adds `X-Frame-Options`, a CSP with `frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'`, `nosniff`, a `Referrer-Policy` and a `Permissions-Policy`, plus HSTS in production. The powered-by header is removed. |
| Production would accept `CORS_ORIGINS=*`, plain-http origins or `COOKIE_SECURE=false` | Medium | Production settings validation refuses all three. |

### Accepted risks and follow-ups

- **No script CSP on the web app.** A strict `script-src` needs per-request nonces, and nonces force every page to render dynamically, which gives up the static shells that `cacheComponents` serves. Re-checked in Phase 11 and kept as an accepted risk: React escapes all rendered text, there is no `dangerouslySetInnerHTML`, and the session cookies are HttpOnly, so an XSS bug couldn't steal tokens.
- **Rate limits were kept in memory**, so they were per process. Resolved in Phase 11: they are stored in Postgres with a per-key advisory lock, so they hold across the several API copies Vercel may run (tested with 30 simultaneous sign-ups: exactly 10 allowed), and the web proxy passes the real client address.
- **Email verification isn't required to use the app**, which matches the PRD: unverified accounts work, and Settings shows "Not verified" with a resend button.

## Performance

- **No N+1 queries.** The query count for `/today`, `/routines`, `/routines/agenda`, `/tasks`, `/statistics` (week and month), `/statistics/summary` and `/users/me/entitlements` is identical for a user with 1 routine and one with 4 routines × 4 activities and 12 tasks. The maximum is 13 queries per request, and a test now enforces both properties.
- **Indexes** cover every hot filter:
  - tasks by user and status / due date / due instant;
  - occurrences by user and period;
  - completions by user and date;
  - task events by task and time;
  - refresh tokens by family.
- **Statistics reads the full occurrence history**, because the longest streak needs it. Measured on an extreme account (10 daily activities with 2 years of history, 7,290 occurrences), a request takes about 160 ms on a laptop. That's acceptable for V1. If it's ever needed, a stored longest-streak value would remove the full scan.

## UX gaps closed

- **Reordering tasks on phones.** The up and down arrows were hidden below 640 px, so phone users couldn't reorder tasks. Each row now has a compact menu with Move up and Move down, and the mobile e2e test covers it.
- **Today backlog "Reschedule"** always moved the task to tomorrow. It now opens a menu with Today, Tomorrow and Someday, matching the PRD ("reschedule or move to Someday"). The original due date is still kept in the task's event history.
- **Statistics activity table on phones** was clipped at the right edge: its 600 px minimum width sat inside a card that hid the overflow. On narrow screens each row now stacks (name, then rate, streak and history), while keeping its table semantics.

## Responsive check

The Today, Routines, Tasks, Statistics and Settings screens were checked at 390, 768 and 1280 px, in both light and dark mode (30 combinations). In every one there was no horizontal overflow and no console errors. The screenshots were also reviewed by eye, which is how the statistics clipping above was found: an overflow check can't see content hidden inside a card.

## How to re-run

```bash
pnpm lint
pnpm test:api                 # needs pulse-db running
pnpm test:web                 # Vitest unit tests
RATE_LIMIT_ENABLED=false pnpm dev:api & pnpm dev:web &
pnpm test:e2e
```
