# Pulse

A personal productivity app for routines and tasks. The product requirements are in [`docs/PRD.md`](docs/PRD.md); the Stitch UI references and design system are in [`docs/design/`](docs/design/).

## Repository layout

```
pulse/
  apps/
    web/        Next.js (App Router) + TypeScript + Tailwind CSS
    api/        FastAPI + SQLAlchemy 2.0 + Alembic (modular monolith)
  docs/         PRD and design references
  infra/        Local infrastructure helpers (Postgres init scripts)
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
