# Pulse data model

The data model as implemented. The source of truth is `apps/api/app/modules/*/models.py` and the Alembic migrations; this page explains the *why*. Product requirements are in [PRD.md](PRD.md) §5.

## Global conventions

| Topic | Rule |
| ----- | ---- |
| Primary keys | UUID (`gen_random_uuid()` server default, `uuid4` client default) |
| Timestamps | `timestamptz`, stored in UTC |
| User-facing dates | `date` columns hold the user's **local** calendar date, computed in their IANA timezone (`users.timezone`) |
| Weekdays | ISO 8601: **1 = Monday … 7 = Sunday**. Weeks run Monday–Sunday |
| Enums | `VARCHAR(32)` + `CHECK` constraint (not native PG enums, so values are easy to add in a migration) |
| Constraint names | Deterministic naming convention (`pk_`, `fk_`, `uq_`, `ix_`, `ck_<table>_<name>`) |
| Ownership | Every user-owned row has `user_id → users.id ON DELETE CASCADE`. Child rows also use **composite foreign keys** that include `user_id` (e.g. an activity's `(routine_id, user_id)` must match a routine's `(id, user_id)`), so the database itself rejects cross-user links |
| History protection | Composite FKs to parents use `NO ACTION`: a routine with activities, or an activity with occurrences, cannot be hard-deleted. Deleting the **user** still removes everything in one statement |

## Tables

```
users ─┬─ subscriptions            (history; tier is derived, never stored on users)
       ├─ refresh_tokens           (hashed, rotating, family-based revocation)
       ├─ user_tokens              (hashed one-time tokens: email verification, password reset)
       ├─ routines ── routine_activities ── routine_occurrences ── routine_completions
       └─ tasks ── task_events
```

### Routines: definition vs. occurrence vs. completion

- **`routine_activities`** is the *definition*: name, icon, `recurrence_type` and `recurrence_config` (JSONB object). It never holds completion state. `is_active = false` means paused; `archived_at` hides it from current views but keeps it in history.
- **`routine_occurrences`** is one expected period of an activity, as inclusive local dates `period_start..period_end`:
  - daily / selected weekdays: a single day (`period_start = period_end = scheduled_date`)
  - weekly and N-times-per-week: Monday..Sunday (`scheduled_date` is null for N-times-per-week)
  - monthly: first..last day of the calendar month
  - `target_count` is **snapshotted** from the activity (e.g. 3 for "3×/week"), so editing the recurrence never rewrites past periods.
  - Unique on `(activity_id, period_start, period_end)`. Including the end date lets a weekly period and a daily period that start on the same Monday coexist if the recurrence changes mid-week.
  - `status`: `pending`, `completed`, `missed`.
- **`routine_completions`** is an actual completion: `completed_at` (UTC instant) plus `completion_date` (the user's local date at that moment). Undo sets `undone_at`; rows are never deleted. A partial unique index allows at most **one live completion per occurrence per day**. The N-per-week target itself is enforced in the service layer under a row lock (Phase 5).

`recurrence_config` shapes:

| `recurrence_type` | config |
| ----------------- | ------ |
| `daily` | `{}` |
| `weekdays` | `{"weekdays": [1, 3, 6]}` |
| `times_per_week` | `{"target_count": 3}` |
| `weekly` | `{"interval": 1}`: once per Monday–Sunday week, on any day |
| `monthly` | `{"interval": 1}`: once per calendar month, on any day |
| `custom` | reserved; the API rejects it until the standard types are reliable |

The API takes and returns recurrence as one object, for example `{"type": "weekdays", "weekdays": [1, 3, 6]}`. Pydantic validates it as a discriminated union (`app/modules/recurrence/schemas.py`):
- Unknown fields are rejected.
- Weekdays must be unique ISO numbers and are stored sorted.
- `target_count` must be 1–7.
- `interval` is fixed at 1 in V1. Every-N-weeks/months would need an anchor date, which isn't modelled yet.

### Routine management rules (Phase 4)

- **Active routine** = `archived_at IS NULL`. The plan's `max_active_routines` (Free: 1) is checked when a routine is created *and* when one is restored. The check runs under a lock on the user's row, so concurrent requests can't exceed it. A downgraded user keeps existing routines but can't add more.
- **Archive vs. delete:**
  - Archive is always allowed and keeps everything.
  - `DELETE` permanently removes a routine or activity only if it has **no occurrences**. Otherwise it returns `409 routine_has_history` / `activity_has_history`, because history is never removed by ordinary operations.
- An archived routine accepts no new, moved or restored activities (`409 routine_archived`). Its activities stay listed under it with `include_archived=true`.
- **Ordering:** `PUT /routines/order` and `PUT /routines/{id}/activities/order` take the complete list of non-archived ids. Missing, extra or duplicate ids return `422 invalid_order`. New and restored items go to the end.

### Tasks

- A task's deadline is **at most one** of:
  - `due_date` (date-only): due on that local calendar date in the user's timezone
  - `due_at` (timestamp): due at that exact instant; its bucket uses the local date of that instant
- `manual_bucket` (`today` / `tomorrow` / `someday`) is **required for undated tasks and forbidden for dated ones** (`ck_tasks_bucket_only_when_undated`), so there is never more than one source of truth for placement.
- The displayed bucket and the backlog flag are **computed** from the deadline, the user's timezone and the status, never stored, and rows are never moved at midnight (Phase 6).
- `status = 'completed'` ⇔ `completed_at IS NOT NULL` (enforced).
- `priority`: `low` / `normal` / `high`, default `normal`. This field comes from the Stitch design rather than the PRD; it was confirmed for V1. Task labels are **not** in V1.
- `task_events` is an append-only history (`created`, `completed`, `reopened`, `rescheduled`, `bucket_changed`, …) with `previous_value` / `new_value` JSONB, e.g. the original due date before a reschedule.

### Subscriptions

- A user with no current subscription is on the **free** plan.
- A partial unique index allows at most one *current* subscription (`active`, `trialing`, `past_due`) per user; ended ones remain as history.
- `provider = 'internal'` until payment integration (post-launch).
- **Entitlements:** `app/modules/subscriptions/entitlements.py` is the only place that maps a plan to what it allows (`max_active_routines`, `routine_statistics`, `historical_analytics`). Services ask it; the frontend reads `GET /api/v1/users/me/entitlements`. Nothing checks plan names directly.
