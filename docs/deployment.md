# Deploying Pulse

Pulse runs entirely on free plans that have no payment method attached. The worst case is "a service pauses until next month", never a bill.

```
Browser ──► Vercel project "pulse" (Next.js, iad1) ──/api/v1/* + proxy secret──► Vercel project "pulse-api" (FastAPI, iad1) ──► Neon Postgres (aws us-east-1)
```

The web app and the API are two separate Vercel projects built from this repo. Both run in Washington DC (iad1), a few milliseconds from the Neon database in AWS US East 1.

**Deviation from the PRD.** The PRD puts the API on Google Cloud Run. In India, Google requires an upfront prepayment to open a billing account, which breaks the "pay nothing" goal, so the API runs as a Vercel Python function instead. A trial deploy of the unchanged app passed every check (sign-up to statistics, proxy guard, cookies, headers) before the switch. The Dockerfile stays, for running the production image locally.

## Free-plan budget

| Service | Free allowance | What Pulse uses |
| --- | --- | --- |
| Vercel Hobby (2 projects) | Per account: 1M function invocations, 4 hours of active CPU, 100 GB transfer a month. Personal, non-commercial use only | The web app and the API. Waiting on the database doesn't count as active CPU. Move to Pro before charging for Premium |
| Neon Free | 100 CU-hours a month (about 400 hours awake at the smallest size), 5 GB transfer, small storage; sleeps after 5 idle minutes | Awake only while in use; a few MB of data |
| GitHub Actions | 2,000 minutes a month (private repo) | About 10 minutes per PR, 5 per deploy, 1 per nightly backup |
| Gmail SMTP | About 500 emails a day | Verification and reset emails |
| Sentry (optional) | Free Developer plan | API errors only, no tracing |

If a Vercel or Neon limit is ever reached, that service pauses until the monthly reset. Neither plan has a card on file, so neither can charge.

**Rules that keep it at $0 and working**

- Anything that pings the API to keep it warm must call `/health`, never `/health/ready`. `/health/ready` queries the database, so Neon would never sleep and would use up its 100 hours mid-month.
- Keep both Vercel projects on Hobby with no card added, and don't add paid add-ons, extra regions, Redis or other services without revisiting this table.
- Rate limits are stored in Postgres (`rate_limit_hits`), so they hold across however many copies of the API Vercel runs. Don't move them back into memory.

## One-time setup

### 1. Neon (database) ✅ done

The project is **Pulse** (`wild-feather-43317832`), in **AWS US East 1** on **Postgres 18**. CI tests against Postgres 18 too. Local development still runs 16 in Docker, which the app supports equally well.

The repo is linked with `neon init`, which created `neon.ts` and `.neon`, and wrote the production branch's credentials to a git-ignored `.env.local` at the repo root. Neither app reads that file. It has two strings:
- **`DATABASE_URL`** is the pooled endpoint (`-pooler` in the host). The **API** uses it: Vercel can run several copies of the API, and Neon's pooler shares a few database connections between them. The API turns off psycopg's server-side prepared statements on pooled URLs.
- **`DATABASE_URL_UNPOOLED`** is the direct endpoint. **Migrations and backups** use it, because they need a session of their own.

**Backups** use `pulse_backup`, a read-only role without Neon's superuser privileges. It was created and checked on 17 Dec 2026:

```bash
neon roles create --name pulse_backup --access read_only --project-id wild-feather-43317832
# Neon grants it SELECT on future tables, but not on future sequences, which pg_dump also reads:
psql "$DATABASE_URL_UNPOOLED" -c "ALTER DEFAULT PRIVILEGES FOR ROLE neondb_owner IN SCHEMA public GRANT SELECT ON SEQUENCES TO pulse_backup"
```

It was tested on a temporary branch of production, which was then deleted:
1. Pulse's migrations ran on the branch.
2. A `pg_dump` as `pulse_backup` read all 11 tables and `task_events_seq_seq`.
3. A write as `pulse_backup` was refused.

### 2. Gmail (email)

Use a dedicated Gmail account for Pulse:
1. Turn on 2-Step Verification.
2. Create an **app password** under Security › App passwords.
3. Keep the 16-letter password in your password manager and note the Gmail address.

### 3. Vercel API project (`pulse-api`)

Created from the CLI, not from a Git import, so pushes never deploy it on their own: only CI does, after migrating the database. `apps/api/vercel.json` also turns Git deploys off, and pins the region to iad1.

```bash
cd apps/api
vercel link --project pulse-api --yes      # creates the project; writes the git-ignored .vercel/
```

Production environment variables (Settings › Environment Variables, or `vercel env add <NAME> production`). Pipe secret values in; never paste them into a terminal history or a chat:

| Name | Value |
| --- | --- |
| `ENVIRONMENT` | `production` |
| `LOG_FORMAT` | `json` |
| `CORS_ORIGINS`, `WEB_APP_URL` | The web app's address, e.g. `https://pulse-iota-indol-46.vercel.app` |
| `DATABASE_URL` | Neon's **pooled** URL |
| `JWT_SECRET` | `openssl rand -base64 48` |
| `PROXY_SECRET` | `openssl rand -hex 32`; the same value goes into the web project |
| `EMAIL_BACKEND` | `smtp` |
| `SMTP_USERNAME` | The Gmail address |
| `SMTP_PASSWORD` | The Gmail app password |
| `SENTRY_DSN` | Optional |

The API refuses to start in production if any required value is missing or weak.

### 4. GitHub (CI/CD and backups)

The **production** environment (restricted to `main`) holds the secrets; repository variables hold the rest.

- **Secrets** in the `production` environment:
  - `DATABASE_URL`: the owner role, **direct** endpoint, used for migrations. ✅
  - `BACKUP_DATABASE_URL`: the `pulse_backup` role, direct endpoint. ✅
  - `VERCEL_TOKEN`: a Vercel access token (Account Settings › Tokens), scoped to the team, used to deploy the API.
- **Variables** (Settings › Secrets and variables › Actions › Variables):
  - `WEB_URL`: the web app's address. ✅
  - `API_URL`: the API's production address, e.g. `https://pulse-api.vercel.app`, for the smoke test.
  - `VERCEL_ORG_ID` and `VERCEL_API_PROJECT_ID`: from `apps/api/.vercel/project.json` after `vercel link`. The deploy job is skipped until `VERCEL_API_PROJECT_ID` is set.
  - `BACKUP_AGE_PUBLIC_KEY`: from `age-keygen -o pulse-backup.key`. Copy the `public key: age1…` line. **Keep `pulse-backup.key` in your password manager, not in the repo.** Without it, backups can't be read.

### 5. First API deploy

Actions › CI › **Run workflow** on `main`. The deploy job migrates the database, deploys, and smoke-tests the API.

### 6. Vercel web project (`pulse`) ✅ imported

1. Imported from GitHub with **Root Directory** `apps/web`; Vercel detects Next.js and pnpm. `apps/web/vercel.json` skips builds for branches other than `main`.
2. Production environment variables:
   - `API_URL`: the API's production address.
   - `PROXY_SECRET`: the same value as the API project's.
3. Settings › Functions › **Function Region**: Washington, D.C. (iad1), next to the API.
4. Redeploy after changing environment variables: they apply only to new deployments.

### 7. Keeping the API warm (optional)

Vercel's Hobby plan has no always-warm option, and its own cron runs at most once a day. A free external pinger (for example cron-job.org) calling `GET <API_URL>/health` every 5 minutes keeps an API copy warm. That's about 8,600 requests a month of a 1M allowance, each a few milliseconds of CPU. It must be `/health` (see the rules above).

### 8. Check production

- The web URL loads over HTTPS.
- Sign up, verify the email from the real inbox, then use Today, Routines, Tasks, Statistics and Settings.
- Run a password reset to the real inbox.
- The API refuses direct calls: `curl <API_URL>/api/v1/users/me` returns `403 proxy_required`.
- Run a backup with Actions › Backup › Run workflow, then download it and test a restore (below).

## Everyday deploys

Merge a PR into `main`. CI then:
1. runs the API and web checks;
2. runs the database migrations over the direct URL;
3. deploys the API to Vercel;
4. smoke-tests it: `/health` and `/health/ready` must answer, and direct API calls must be refused.

Vercel deploys the web app from the same commit through its Git integration, at the same time.

**Migrations must be backward compatible.** They run before the new API goes live, and the web app may go live before or after the API. Add columns and tables in one release, start using them in the same or a later release, and remove old ones only in a later release, once nothing reads them.

## Rollback

**API and web:** Vercel › the project › Deployments › pick the previous production deployment › **Instant Rollback**. It takes seconds and doesn't rebuild. (`vercel rollback` does the same from the CLI.) The next deploy from `main` replaces it, so fix the problem with a new commit rather than rewriting history.

**Database:**
- **Recent mistake:** use Neon's point-in-time restore (Branches › Restore). The free plan's history window is short, a matter of hours.
- **Anything older:** restore a nightly backup, as below.

## Restore from a backup

```bash
gh run download <backup-run-id> --repo harsh-narayan-17/pulse     # or download it from the Actions run
age --decrypt --identity pulse-backup.key --output pulse.dump pulse-<date>.dump.age
# Into a NEW Neon branch or database first, and check it before switching anything:
docker run --rm -i postgres:18-alpine pg_restore --no-owner --dbname "<target-url>" < pulse.dump
```

`pg_restore` 18 warns `unrecognized configuration parameter "transaction_timeout"` on Postgres 16 servers. That warning is expected and harmless: this procedure was rehearsed locally and every row matched.

## Operations

- **Logs:** Vercel › `pulse-api` › Logs, or `vercel logs <API_URL>` from `apps/api`. Every line is JSON and carries `request_id`, which users also see in error messages. The Hobby plan keeps runtime logs only briefly, so set up Sentry for anything you need to look back on.
- **Errors:** Sentry, when `SENTRY_DSN` is set. Reports contain no cookies, request bodies, query strings or user details.
- **Rotate a secret:**
  1. `vercel env rm <NAME> production`, then pipe the new value into `vercel env add <NAME> production` (from `apps/api`).
  2. Redeploy by re-running CI on main.
  3. For the proxy secret, update the web project's `PROXY_SECRET` too and redeploy it. Requests fail between the two deploys, so do both together.
  4. Rotating the JWT secret signs everyone out.
- **If a free limit is reached**, Vercel or Neon pauses that service until the monthly reset. Check the project's Usage page to see what grew.
