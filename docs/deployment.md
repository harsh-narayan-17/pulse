# Deploying Pulse

Pulse runs entirely on free tiers. A budget kill switch makes the worst case "the API goes offline", never a bill.

```
Browser ──► Vercel (Next.js, iad1) ──/api/v1/* + proxy secret──► Cloud Run (FastAPI, us-east4) ──► Neon Postgres (aws us-east-1)
                                                                   ▲
                       Cloud Scheduler: GET /health every 5 min ───┘   (keeps the API warm; never touches the database)
```

All three services run in US East, a few milliseconds apart, so each API request's database queries stay fast. Outbound data from Cloud Run is only free within North America.

## Free-tier budget

| Service | Free allowance | What Pulse uses |
| --- | --- | --- |
| Vercel Hobby | Personal, non-commercial use | The web app. Move to Pro before charging for Premium. |
| Cloud Run | 180k vCPU-seconds, 360k GiB-seconds and 2M requests a month; 1 GiB egress within North America | 1 instance at most, scales to zero, ~9k warm-up pings a month |
| Neon | 100 CU-hours a month (about 400 hours awake at the smallest size), 5 GB transfer, small storage; sleeps after 5 idle minutes | Awake only while in use; a few MB of data |
| Artifact Registry | 0.5 GB | 3 newest images (~80 MB each), older ones deleted daily |
| Secret Manager | 6 active secret versions, 10k reads a month | 4 secrets |
| Cloud Scheduler | 3 jobs per billing account | 1 (the warm-up ping) |
| GitHub Actions | 2,000 minutes a month (private repo) | ~10 minutes per PR, ~5 per deploy, ~1 per nightly backup |
| Gmail SMTP | ~500 emails a day | Verification and reset emails |
| Sentry (optional) | Free Developer plan | API errors only, no tracing |

**Rules that keep it at $0**

- Never set Cloud Run `--min-instances` above 0. An always-on instance costs about $45 a month; the warm-up ping does the same job for free.
- The ping must stay on `/health`. Pinging `/health/ready` would query the database every 5 minutes, so Neon would never sleep and would exhaust its 100 hours mid-month.
- Keep `--max-instances 1`. It caps cost, and the in-memory rate limiter is only correct within a single instance.
- Don't add load balancers, Redis, extra regions or paid add-ons without revisiting this table.

## One-time setup

### 1. Neon (database)

The project is **Pulse** (`wild-feather-43317832`), in **AWS US East 1** on **Postgres 18**. CI tests against Postgres 18 too. Local development still runs 16 in Docker, which the app supports equally well.

The repo is linked with `neon init`, which created `neon.ts` and `.neon`, and wrote the production branch's credentials to a git-ignored `.env.local` at the repo root. Neither app reads that file. It has two strings:
- **`DATABASE_URL_UNPOOLED`** is the direct endpoint. This is the one the API and migrations use. The app keeps its own small connection pool, and the pooled endpoint can conflict with psycopg's prepared statements.
- `DATABASE_URL` is the pooled endpoint (`-pooler` in the host). It's unused.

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

The GitHub `production` environment, restricted to `main`, holds:
- `DATABASE_URL`: the owner role, direct endpoint, used for migrations;
- `BACKUP_DATABASE_URL`: the `pulse_backup` role, direct endpoint.

### 2. Gmail (email)

Use a dedicated Gmail account for Pulse:
1. Turn on 2-Step Verification.
2. Create an **app password** under Security › App passwords.
3. Note the 16-letter password and the Gmail address.

### 3. Google Cloud (API)

```bash
gcloud auth login
gcloud projects create pulse-prod-<suffix>      # or use an existing project
gcloud billing accounts list                     # note the ACCOUNT_ID
PROJECT_ID=pulse-prod-<suffix> BILLING_ACCOUNT=<ACCOUNT_ID> infra/gcp/setup.sh
```

The script is safe to re-run, and it never prints secret values. It sets up:
- the APIs it needs;
- the image registry, with cleanup;
- service accounts;
- secrets: it generates the JWT and proxy secrets, and asks for the Neon URL and the Gmail app password;
- keyless GitHub deploys, limited to `main`;
- the budget and its kill switch.

At the end it prints the GitHub variables to set.

### 4. GitHub (CI/CD and backups)

1. **Environment:** in Settings › Environments, create an environment named **production**, and restrict it to the `main` branch.
2. **Variables** (Settings › Secrets and variables › Actions › Variables):
   - `GCP_PROJECT_ID`, `GCP_REGION`, `GCP_WIF_PROVIDER`, `GCP_DEPLOY_SA`, `GCP_RUNTIME_SA`: printed by the setup script.
   - `WEB_URL`: the Vercel address, for example `https://pulse-<name>.vercel.app`. The project name decides it, so it's known before the first deploy.
   - `SMTP_USERNAME`: the Gmail address.
   - `SENTRY_DSN`: optional.
   - `BACKUP_AGE_PUBLIC_KEY`: from `age-keygen -o pulse-backup.key`. Copy the `public key: age1…` line. **Keep `pulse-backup.key` in your password manager, not in the repo.** Without it, backups can't be read.
3. **Secrets in the production environment:**
   - `DATABASE_URL`: the Neon direct connection string, used to run migrations.
   - `BACKUP_DATABASE_URL`: the `pulse_backup` role's connection string.

### 5. First API deploy

Actions › CI › **Run workflow** on `main`. Once the API job is green:

```bash
infra/gcp/setup.sh warm            # with the same PROJECT_ID; starts the warm-up ping
gcloud run services describe pulse-api --region us-east4 --format 'value(status.url)'
```

### 6. Vercel (web app)

1. Import the GitHub repo. Set **Root Directory** to `apps/web`; Vercel detects Next.js and pnpm. The project name should match `WEB_URL`.
2. Environment variables, for Production:
   - `API_URL`: the Cloud Run URL from step 5.
   - `PROXY_SECRET`: the value of `gcloud secrets versions access latest --secret pulse-proxy-secret`. Paste it directly into Vercel and don't save it anywhere else.
3. Leave the function region at the default, **Washington D.C. (iad1)**, next to the API.
4. Deploy. `apps/web/vercel.json` skips builds for branches other than `main`. A preview build would talk to the production API, and the API would refuse it anyway.

### 7. Check production

- The web URL loads, and the browser address bar shows HTTPS.
- Sign up, verify the email from the real inbox, then use Today, Routines, Tasks, Statistics and Settings.
- Run a password reset to the real inbox.
- The API URL refuses direct calls: `curl <api>/api/v1/users/me` returns `403 proxy_required`.
- Run a backup with Actions › Backup › Run workflow, then download it and test a restore (below).

## Everyday deploys

Merge a PR into `main`. CI then:
1. runs the API and web checks;
2. builds and pushes the API image;
3. runs the database migrations;
4. deploys the new image to Cloud Run;
5. smoke-tests it: `/health` must answer, and direct API calls must be refused.

Vercel deploys the web app from the same commit at the same time.

**Migrations must be backward compatible.** They run before the new API goes live, and Vercel may finish before or after Cloud Run. Add columns and tables in one release, start using them in the same or a later release, and remove old ones only in a later release, once nothing reads them.

## Rollback

**API:** shift traffic back to the previous revision. This takes seconds and doesn't rebuild anything.

```bash
gcloud run revisions list --service pulse-api --region us-east4
gcloud run services update-traffic pulse-api --region us-east4 --to-revisions <previous-revision>=100
```

The next deploy from `main` moves traffic to the new revision again. Fix the problem with a new commit rather than rewriting history.

**Web:** Vercel › Deployments › pick the previous production deployment › **Instant Rollback**.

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

- **Logs:** run `gcloud run services logs read pulse-api --region us-east4`, or use the Cloud Console. Every line is JSON and carries `request_id`, which users also see in error messages.
- **Errors:** Sentry, when `SENTRY_DSN` is set. Reports contain no cookies, request bodies, query strings or user details.
- **Rotate a secret:**
  1. `printf %s "<new>" | gcloud secrets versions add <name> --data-file=-`
  2. Redeploy by re-running CI on main.
  3. **Disable the old version** (`gcloud secrets versions disable <n> --secret <name>`) to stay within 6 active versions.
  4. For the proxy secret, also update Vercel's `PROXY_SECRET` and redeploy the web app.
  5. Rotating the JWT secret signs everyone out.
- **If the kill switch fires**, billing on the project is turned off and the API stops serving.
  1. Find out what cost money, using Billing › Reports.
  2. Fix it.
  3. Re-link billing with `gcloud billing projects link <project> --billing-account <id>`.

  Budget alerts can lag spend by a few hours, so the switch caps a runaway cost at a few cents rather than guaranteeing exactly zero.
