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
- **`routine_completions`** is an actual completion: `completed_at` (UTC instant) plus `completion_date` (the user's local date at that moment). Undo sets `undone_at`; rows are never deleted. A partial unique index allows at most **one live completion per occurrence per day**. The N-per-week target itself is enforced in the service layer under a row lock (see below).

`recurrence_config` shapes:

| `recurrence_type` | config |
| ----------------- | ------ |
| `daily` | `{}` |
| `weekdays` | `{"weekdays": [1, 3, 6]}` |
| `times_per_week` | `{"target_count": 3}` |
| `weekly` | `{"interval": 1}`: once per Monday–Sunday week, on any day |
| `monthly` | `{"interval": 1}`: once per calendar month, on any day |
| `custom` | reserved; the API rejects it. Deferred past V1 (PRD: only after the standard types are reliable) |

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

### Routine execution (Phase 5)

The recurrence engine (`app/modules/recurrence/engine.py`) is pure date arithmetic on the user's **local** dates: given a recurrence and a day, it returns the period that day belongs to. It never reads the clock or the database. The frontend never computes schedules; it shows what `GET /routines/agenda` returns.

- **No cron job.** `routine_activities.scheduled_through` is the last local date whose periods have been written. Each read or change of a user's routines writes the periods since then, up to today (`INSERT … ON CONFLICT DO NOTHING`, so repeating it is harmless). Periods that ended before today below their target become `missed`. They are recorded, never carried into the next period.
- **Today** is `now()` in the user's IANA timezone, so days roll over at their midnight, including across DST. Weeks are Monday–Sunday, months are calendar months.
- **A period already under way** when an activity starts being expected gets a target capped to the days left. "3 times a week" created on a Saturday expects 2.
- **Schedule changes** first record the past under the old definition, then drop the current period if nothing was done in it:
  - **Pause, archive, archive the routine:** no new periods while inactive, and paused days are never back-filled or counted as missed. Resuming or restoring starts from that day.
  - **New recurrence:** applies from today; past periods keep their targets. If the current period has progress and the same dates (e.g. 3→5 a week), it takes the new target, capped to what's still possible: 2 done + 5 days left → 2/5.
- **Complete:** `POST /activities/{id}/complete` with an optional `{"date": "YYYY-MM-DD"}` (default today).
  - It's idempotent per day.
  - A past date is a correction and can turn a missed period into completed.
  - Errors: `422 date_in_future`, `422 not_scheduled`, `409 target_reached`, `409 activity_paused` (today only), `409 activity_archived`.
- **Reopen:** `POST /activities/{id}/reopen` sets `undone_at`; the row is never deleted. Reopening something that isn't done is a no-op.
- **Concurrency:** completing and reopening lock the activity row, so simultaneous requests for one activity run in turn. The partial unique index is the backstop against same-day duplicates. Both are covered by threaded tests.
- **History** means at least one completion row, live or undone. Pending or missed periods alone are expectations, so an activity with no completions can still be deleted, along with its periods.
- **Agenda:** `GET /routines/agenda?date=` (default today) groups activities by routine, each with its period, `completed_count`/`target_count`, `completion_dates` and status, plus a summary. Today lists active activities only; a past date lists what was expected then, including activities archived since.

### Tasks

- A task's deadline is **at most one** of:
  - `due_date` (date-only): due on that local calendar date in the user's timezone
  - `due_at` (timestamp): due at that exact instant; its bucket uses the local date of that instant
- `manual_bucket` (`today` / `tomorrow` / `someday`) is **required for undated tasks and forbidden for dated ones** (`ck_tasks_bucket_only_when_undated`), so there is never more than one source of truth for placement.
- The displayed bucket and the backlog flag are **computed** from the deadline, the user's timezone and the status, never stored, and rows are never moved at midnight (Phase 6).
- `status = 'completed'` ⇔ `completed_at IS NOT NULL` (enforced).
- `priority`: `low` / `normal` / `high`, default `normal`. This field comes from the Stitch design rather than the PRD; it was confirmed for V1. Task labels are **not** in V1.
- `task_events` is an append-only history (`created`, `completed`, `reopened`, `rescheduled`, `bucket_changed`, …) with `previous_value` / `new_value` JSONB, e.g. the original due date before a reschedule.

### Task management rules (Phase 6)

Placement is computed on every read by `app/modules/tasks/placement.py` from the deadline, the user's timezone and the current time. Nothing is stored or moved at midnight.

| Task | Bucket | Backlog | Overdue |
|---|---|---|---|
| Undated | its `manual_bucket` | never | never |
| Due today or earlier | Today | pending and due before today | pending and (backlog, or `due_at` has passed) |
| Due tomorrow | Tomorrow | no | no |
| Due after tomorrow | Someday, shown with its date | no | no |

- **Moving a task.** Requests may send a `schedule` of `today`, `tomorrow` or `someday`, and the server resolves it in the user's timezone. Today and Tomorrow set a real `due_date`, so a task placed on Tomorrow moves to Today on its own at local midnight. Someday clears the deadline. The client never computes local dates.
- **Deadlines.** A request may send `due_date` plus an optional `due_time`, and the server converts them to a `due_at` instant. Only one of `due_date`, `schedule` or `bucket` may be sent. Sending any of these replaces the whole placement, and an unchanged placement records no event.
- **Events.** A move between two undated buckets records `bucket_changed`. Every other placement change records `rescheduled`. Both keep the previous deadline. Events are ordered by an identity column, `seq`, because events written in the same transaction share a timestamp.
- **Complete and reopen** are idempotent.
- **Archive and delete.** Removing a task in the UI archives it and offers Undo, which restores it. Archived tasks can't be edited. `DELETE` permanently removes a task only if it was never completed (otherwise `409 task_has_history`).
- **Lists.** `GET /tasks?state=current` (the default) returns pending tasks plus those completed since the start of today in the user's timezone, so today's finished work stays visible. `pending` and `completed` give exactly those. Filters: `bucket`, `backlog`, `priority`, `q`, `archived`. Sort: `manual` (default), `due`, `priority` or `created`. `PUT /tasks/order` takes any subset of ids, and those tasks swap their existing positions.

### Today screen (Phase 7)

`GET /today` returns everything the Today screen shows in one response:
- the date, the user's timezone and the current week's bounds;
- today's routine activities with each one's period progress (the same rules as `GET /routines/agenda`);
- the user's active routines, used for the empty state and quick-add;
- Today's tasks in manual order: open, backlog, and completed since local midnight;
- the number of open tasks for tomorrow;
- a progress summary. A flexible weekly activity counts as done only once its weekly target is met. Backlog tasks are counted inside Today's task total, not shown as a fourth bucket.

Completing, reopening and creating still use the routine and task endpoints. The web app updates the Today cache optimistically and then refetches `GET /today`.

### Statistics and plans (Phase 8)

Statistics are calculated by `app/modules/statistics/` from recorded periods and live completions, never from current checkbox state. The arithmetic is pure (`calc.py`) and unit-tested.

- **Each expected period counts once, on its "attributed day".**
  - A single-day period (daily, selected weekdays) counts on its scheduled date.
  - A multi-day period (N times a week, weekly, monthly) counts on the day its target was reached, or on its last day if it was missed. Rest days of a flexible goal are never failures.
- **Open periods.** Today's open items count as "not done yet". An open weekly or monthly goal isn't counted until it is met or ends.
- **No data.** A rate with nothing expected is `null` (shown as "—" or "not enough history"), never 0%.
- **Day streaks** count consecutive scheduled days on which every daily or selected-weekday activity was done. Days with nothing scheduled are skipped. An open today doesn't break the streak. Flexible, weekly and monthly goals are measured per period ("2/4 weeks hit").
- **Archived and paused activities** stay in reports while they have history in the selected window, marked as such.
- **Plans:**
  - `GET /statistics/summary` works on every plan: the current week so far.
  - `GET /statistics?range=week|month` is Premium. Routes declare the feature they need with `require_feature(...)` from the entitlement service, and a Free user gets `403 premium_required`.
- **Changing plan.** Billing isn't integrated. `PUT /users/me/plan` switches plan in development and test, and returns 404 in production. Downgrading keeps existing routines but blocks new ones until the user is under the limit.

### Account settings (Phase 9)

- **Timezone changes** apply to everything computed from now on: today, tomorrow, buckets, schedules and statistics windows. Nothing stored is rewritten:
  - completions keep their recorded local `completion_date`;
  - `due_at` instants stay the same instant, so they are shown at the new local time;
  - date-only `due_date` values keep their calendar date.

  The web app refetches all data after a timezone change.
- **Password change** (`POST /auth/password/change`):
  - needs the current password (`400 invalid_password` otherwise);
  - rejects the same password (`password_unchanged`);
  - keeps this session and revokes every other one;
  - emails the owner;
  - is rate-limited per user.
- **Account deletion** (`DELETE /users/me` with `{"password"}`):
  - needs the password again;
  - deletes the `users` row, and every table references `users` with `ON DELETE CASCADE`, so routines, activities, periods, completions, tasks, task events, subscriptions and tokens go in the same statement;
  - clears the session cookies;
  - frees the email address for re-registration.

### Subscriptions

- A user with no current subscription is on the **free** plan.
- A partial unique index allows at most one *current* subscription (`active`, `trialing`, `past_due`) per user; ended ones remain as history.
- `provider = 'internal'` until payment integration (post-launch).
- **Entitlements:** `app/modules/subscriptions/entitlements.py` is the only place that maps a plan to what it allows (`max_active_routines`, `routine_statistics`, `historical_analytics`). Services ask it; the frontend reads `GET /api/v1/users/me/entitlements`. Nothing checks plan names directly.
