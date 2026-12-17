# Pulse

A personal productivity app for routines and tasks. The product requirements are in [`docs/PRD.md`](docs/PRD.md); the Stitch UI references and design system are in [`docs/design/`](docs/design/).

## Repository layout

```
pulse/
  apps/
    web/        Next.js (App Router) + TypeScript + Tailwind CSS
    api/        FastAPI + SQLAlchemy 2.0 + Alembic (modular monolith)
  docs/         PRD and design references
  infra/        Postgres init scripts; gcp/ holds the Google Cloud setup and billing kill switch
  .github/      CI, deploy and nightly backup workflows
  docker-compose.yml
```

`packages/shared` from the PRD's suggested layout is intentionally not created yet; it will be added only when the frontend and backend actually share code (e.g. generated API types).

## Prerequisites

| Tool | Version |
| ---- | ------- |
| Node.js | 22+ (see `.nvmrc`) |
| pnpm | 10+ |
| Python | 3.13 |
| [uv](https://docs.astral.sh/uv/) | 0.12+ |
| Docker | with Compose v2 |

## Local setup

```bash
# 1. Install dependencies
pnpm install
(cd apps/api && uv sync)

# 2. Environment files
cp apps/api/.env.example apps/api/.env
cp apps/web/.env.example apps/web/.env.local

# 3. Start PostgreSQL (host port 5433) and run migrations
pnpm db:up
pnpm db:migrate

# 4. Run the apps (two terminals)
pnpm dev:api    # http://localhost:8000  (docs at /docs)
pnpm dev:web    # http://localhost:3000
```

The Postgres container creates two databases: `pulse` (development) and `pulse_test` (used by pytest). Port 5433 is used on the host so a locally installed PostgreSQL on 5432 doesn't conflict.

## Health checks

| App | Endpoint | Meaning |
| --- | -------- | ------- |
| API | `GET /health` | Process is up (no DB access) |
| API | `GET /health/ready` | Process is up and PostgreSQL is reachable (503 otherwise) |
| Web | `GET /api/health` | Next.js server is up |

Feature endpoints will live under `/api/v1/`.

## Quality checks

```bash
pnpm lint        # ESLint, tsc, Prettier (web) + Ruff, Ruff format, mypy --strict (api)
pnpm format      # auto-format both apps
pnpm test:api    # pytest (requires the db container)
pnpm test:e2e    # Playwright smoke tests (requires db, API and web running; see below)
```

End-to-end tests drive a real browser at 1440px and 390px. They sign up several users, so start the API with rate limiting off:

```bash
pnpm --filter web exec playwright install chromium   # once
RATE_LIMIT_ENABLED=false pnpm dev:api                # terminal 1
pnpm dev:web                                         # terminal 2
pnpm test:e2e                                        # terminal 3
```

## Database migrations

```bash
cd apps/api
uv run alembic revision --autogenerate -m "describe change"
uv run alembic upgrade head
uv run alembic downgrade -1
```

`DATABASE_URL` is read from `apps/api/.env` via `app/core/config.py`; `alembic.ini` contains no credentials. Models are registered in `app/core/model_registry.py`. A test fails if a model changes without a matching migration.

The schema and its conventions (timezones, ISO weekdays, deadline rules, ownership constraints) are documented in [`docs/data-model.md`](docs/data-model.md).

## Authentication

Cookie-based sessions (Argon2id passwords, 15-minute JWT access cookie, rotating refresh cookie, immediate logout). Endpoints, security design and rate limits are in [`docs/auth.md`](docs/auth.md). In development, verification and password-reset emails are printed to the API log.

To try it in Swagger, open http://localhost:8000/docs and call `POST /api/v1/auth/register`; the cookies are then used automatically for `/api/v1/users/me`.

## Frontend conventions

- Next.js 16 App Router. `src/app/(auth)` holds the sign-in screens. `src/app/(app)` holds the signed-in screens inside the shared `AppShell`, with a sidebar on desktop and a top bar, bottom tabs and FAB on mobile.
- The browser only ever calls `/api/v1/*` on the web origin. `next.config.ts` rewrites that to `API_URL` so session cookies stay first-party. `src/proxy.ts` redirects page requests based on whether a session cookie exists; the API still authenticates every call.
- `src/lib/api/client.ts` is the only fetch path. It parses the error envelope into `ApiError`, and on a `401` it refreshes once (de-duplicated across concurrent requests) and retries. Server state lives in TanStack Query (`src/lib/auth/hooks.ts`); forms use React Hook Form + Zod.
- **Design tokens** come from `docs/design/pulse_design_system.md` and live in `src/app/globals.css`, in light and dark (`.dark` class via next-themes). Use the Pulse names in app code: `bg-surface`, `bg-card`, `text-on-surface-variant`, `border-hairline`, `text-body-md`, `text-label-sm`, `font-mono text-mono-sm`, and so on.
  - Spacing follows the 4px grid on Tailwind's numeric scale: xs=1, sm=2, md=3, lg=4, xl=6, 2xl=8, 3xl=12. Don't add named `--spacing-*` tokens; in Tailwind v4 they hijack `max-w-sm` and friends.
  - `cn()` (`src/lib/utils.ts`) knows the custom type scale, so `text-body-md` and `text-on-surface` merge correctly.
- Components:
  - `src/components/ui` holds the shadcn primitives restyled to Pulse.
  - `src/components/pulse` holds the shared Pulse pieces: page header, panels, pills, progress bar, routine ring and task checkbox, segmented tabs, form fields, empty/loading/error states, upgrade dialog, and the activity icon set (Lucide).
  - Screen-specific code lives in `src/features/<screen>`.
- Today, Tasks, Routines and Statistics run on an in-memory sample workspace (`src/features/demo`) until their APIs land in Phases 4–8. Sign-in, sign-up, password reset, email verification and Settings (profile, timezone, theme, sign out / sign out everywhere) use the real API.

## Backend conventions

- Synchronous SQLAlchemy 2.0 with psycopg 3. FastAPI runs sync handlers in a threadpool, which keeps transactions, row locking and tests simple.
- Modules live in `app/modules/<name>/` (routes → services → data access → models/schemas). Business logic stays out of route handlers and out of the frontend.
- All timestamps are stored in UTC; user-facing dates are evaluated in the user's IANA timezone.
- Errors always use one envelope: `{"error": {"code", "message", "details"?, "request_id"}}`. Services raise `AppError` subclasses from `app/core/exceptions.py`; unexpected exceptions become a logged 500 without leaking internals.
- Every response carries an `X-Request-ID` header (an incoming one is reused if it's safe). Logs are JSON lines when `LOG_FORMAT=json`.
- List endpoints use `Page[T]` with `limit` (1–100, default 50) and `offset` (`app/common/pagination.py`).
- Request bodies extend `APIInput`: unknown fields are rejected and strings are trimmed.
- Tests run against the `pulse_test` database, migrated from scratch once per run; each test runs inside a transaction that is rolled back.

## Git workflow

- `main` holds reviewed work. Each PRD phase is built on its own branch (`phase-N-short-name`) and merged after review.
- Commits follow [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `chore:`, `docs:`, `test:`, `refactor:`, optionally scoped, e.g. `feat(api): add task endpoints`.
- Never commit `.env` files; update the matching `.env.example` instead.

## Deployment

Production runs at $0 on Vercel (web), Cloud Run (API) and Neon (Postgres), with a billing kill switch. Setup, everyday deploys, rollback and restore are in [`docs/deployment.md`](docs/deployment.md).
