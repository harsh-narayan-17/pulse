# Authentication

How Pulse signs users in and keeps sessions secure. The code is in `apps/api/app/modules/auth/`.

## Endpoints (`/api/v1`)

| Method | Path | Auth | Purpose |
| ------ | ---- | ---- | ------- |
| POST | `/auth/register` | – | Create account, sign in, email a verification link |
| POST | `/auth/login` | – | Sign in |
| POST | `/auth/refresh` | refresh cookie | Rotate tokens (call on a `401` from any endpoint) |
| POST | `/auth/logout` | cookies | End this session |
| POST | `/auth/logout-all` | ✔ | End every session of the user |
| POST | `/auth/verify-email` | – | Confirm email with the token from the link |
| POST | `/auth/verify-email/resend` | ✔ | Send a new verification link |
| POST | `/auth/password-reset/request` | – | Email a reset link (always `202`) |
| POST | `/auth/password-reset/confirm` | – | Set a new password with the token; ends all sessions |
| GET / PATCH | `/users/me` | ✔ | Profile: name, timezone (IANA) |

## Sessions

- **Passwords:** hashed with Argon2id (argon2-cffi defaults, RFC 9106). They are upgraded transparently on login if the parameters are strengthened, and taken verbatim (never trimmed), 8–128 characters.
- **Cookies only:** no tokens in response bodies or JavaScript.

  | Cookie | Contents | Lifetime | Path |
  | ------ | -------- | -------- | ---- |
  | `pulse_access` | JWT (HS256): `sub` user, `sid` session, `jti` | 15 min | `/` |
  | `pulse_refresh` | random opaque token (only its SHA-256 is stored) | 30 days | `/api/v1/auth` |
  | `pulse_session` | `1`: no secret; tells the web app's route guard a session may exist | 30 days | `/` |

  Both are `HttpOnly`, `SameSite=Lax`, and `Secure` in production.
- **Immediate logout:** a session is a *family* of refresh tokens. Every authenticated request checks the access token's `sid` family is still live, so logout, logout-all and password reset take effect at once rather than when the JWT expires.
- **Rotation and theft detection:** each refresh issues a new refresh token and revokes the old one. Replaying a rotated token revokes the whole session. Exception: within **30 s** of the rotation (two tabs refreshing together), a sibling token is issued instead.
- **Email verification:** does not block using the app; the profile exposes `email_verified`. Tokens are single-use, last 48 h, and requesting a new link invalidates the previous one.
- **Password reset:** tokens are single-use and last 60 min. Requests always return `202`, so they don't reveal whether an account exists, and the reset signs out every session.
- **Login failures:** unknown email and wrong password return the same error, and take the same time.

## Browser integration (Phase 3)

The browser must reach the API **through the web app's own origin**: Next.js rewrites `/api/v1/*` to the FastAPI service. That keeps the cookies first-party (no third-party-cookie blocking between `*.vercel.app` and `*.run.app`). The refresh cookie's path `/api/v1/auth` matches through the proxy. On any `401`, the client calls `/auth/refresh` once (de-duplicated across concurrent requests) and retries the request; if refresh fails, it sends the user to sign in.

## Abuse protection

- **CSRF:** `SameSite=Lax` cookies, plus a check that a state-changing request carrying an `Origin` header comes from `CORS_ORIGINS` / `WEB_APP_URL`.
- **Rate limits:** in-process sliding windows (per API instance; move to Redis only if needed).

  | Endpoint | Limit |
  | -------- | ----- |
  | login | 20 / 5 min per IP and 10 / 15 min per email |
  | register | 10 / h per IP |
  | refresh | 60 / min per IP |
  | reset request | 10 / h per IP and 3 / h per email |
  | reset confirm, verify-email | 20 / h per IP |
  | resend verification | 3 / h per user |

  Behind proxies, set `FORWARDED_HOPS` to the number of trusted proxies; the client IP is read that many entries from the right of `X-Forwarded-For`, never the spoofable leftmost value.

  The Next.js rewrite does **not** append the browser's IP to `X-Forwarded-For`; it forwards whatever header the request arrived with (verified with a header echo). So:
  - Local dev: every browser reaches the API as `127.0.0.1`, which means limits are per machine. The e2e suite therefore runs against an API started with `RATE_LIMIT_ENABLED=false`.
  - Production (Phase 11): set `FORWARDED_HOPS` to match the real chain. That chain is the platform edge in front of Next.js, which sets the header, plus each proxy in front of the API that appends to it. Verify it with a header echo before launch, and never trust the leftmost entry.
- **Ownership:** `app/common/ownership.get_owned_or_404` loads user-owned rows by `(id, user_id)` and returns `404` for other users' resources. This is on top of the database's composite foreign keys.

## Email

`EMAIL_BACKEND=console` prints emails, including their links, to the API log during development. Tests use an in-memory outbox. A real provider (Resend) is wired in Phase 11.
