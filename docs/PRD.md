# Pulse — Product Requirements Document & End-to-End Development Plan

**Product:** Pulse
**Type:** Personal productivity and routine-tracking web application
**Document status:** Development blueprint
**Primary goal:** Build a production-ready, mobile-friendly productivity app focused on routines, tasks, execution, and consistency.

---

# 1. Product Overview

## 1.1 What is Pulse?

Pulse is a personal productivity application that helps users manage recurring routines and independent tasks without the complexity of a full project-management tool.

It has two equally important pillars:

1. **Routines:** Recurring activities that users want to perform consistently.
2. **Tasks:** Individual things users need to get done, organized by when they intend to do them.

Pulse should make it easy to answer three questions:

- What should I do today?
- What have I completed?
- How consistently am I following through?

The product should be simple enough to use every day, while maintaining enough historical information to provide meaningful insights over time.

## 1.2 Product principles

1. Simplicity over feature count.
2. Routines and tasks have equal importance.
3. Execution should require minimal interaction.
4. Historical data should never be lost because of a daily or weekly reset.
5. Recurrence logic must be predictable and timezone-aware.
6. Mobile-first, with a polished desktop experience.
7. Premium features should enhance insights and organization, not restrict basic productivity.
8. Avoid unnecessary infrastructure and premature optimization.

## 1.3 What Pulse is not

Do not turn Pulse into:

- A project-management platform.
- A notes or document editor.
- A calendar replacement.
- A collaboration or social productivity platform.
- A Pomodoro or focus timer.
- An AI chatbot.
- A mood tracker.
- A gamified habit application.
- A finance or expense tracker.

Keep the product focused.

---

# 2. Technology Stack

## 2.1 Recommended stack

| Layer             | Technology            | Purpose                       |
| ----------------- | --------------------- | ----------------------------- |
| Frontend          | Next.js               | Web application               |
| Language          | TypeScript            | Frontend type safety          |
| Styling           | Tailwind CSS          | Styling                       |
| UI components     | shadcn/ui             | Reusable components           |
| Icons             | Lucide                | Icons                         |
| Server state      | TanStack Query        | API data fetching and caching |
| Forms             | React Hook Form + Zod | Forms and validation          |
| Backend           | Python + FastAPI      | REST API                      |
| ORM               | SQLAlchemy 2.0        | Database access               |
| Migrations        | Alembic               | Database schema migrations    |
| Database          | PostgreSQL            | Primary data storage          |
| Authentication    | FastAPI + JWT         | User authentication           |
| Password hashing  | Argon2id              | Secure password storage       |
| Background jobs   | Initially none        | Add only when needed          |
| Testing           | Pytest + Playwright   | Backend and end-to-end tests  |
| API documentation | OpenAPI / Swagger     | API documentation             |

## 2.2 Hosting and deployment

| Component              | Provider                            |
| ---------------------- | ----------------------------------- |
| Frontend               | Vercel                              |
| Backend                | Google Cloud Run                    |
| PostgreSQL             | Neon                                |
| Redis, if needed later | Upstash                             |
| Source control         | GitHub                              |
| CI/CD                  | GitHub Actions                      |
| Error monitoring       | Sentry                              |
| Email delivery         | Resend or another suitable provider |
| DNS/CDN                | Cloudflare                          |

Important: Free tiers have quotas, restrictions, and potential changes. Configure billing alerts and verify current pricing before deployment.

## 2.3 Architecture

Use a **modular monolith**, not microservices.

The frontend communicates with the FastAPI backend through REST APIs. The backend owns all business logic, recurrence calculations, authorization, and database access.

High-level architecture:

```
User
  |
  v
Next.js Frontend
  |
  | HTTPS / REST
  v
FastAPI Backend
  |
  +---- Authentication
  |
  +---- User Management
  |
  +---- Routines
  |
  +---- Routine Execution
  |
  +---- Tasks
  |
  +---- Statistics
  |
  +---- Subscription / Entitlements
  |
  v
PostgreSQL
```

Do not introduce Redis, Celery, microservices, or a separate worker deployment during the initial build.

---

# 3. Functional Requirements

## 3.1 Authentication and user accounts

Users must be able to:

- Register using email and password.
- Log in.
- Log out.
- Maintain an authenticated session.
- Reset forgotten passwords.
- Verify their email address.
- Update basic account settings.

Each user must have:

- Unique ID.
- Name.
- Email.
- Password hash.
- Timezone.
- Account creation timestamp.
- Subscription tier.

Timezone is important because routines and tasks must be evaluated against the user's local date, not the server's date.

Default timezone should be detected from the browser during onboarding, with the option to change it.

## 3.2 Routines

A routine is a collection of recurring activities.

Example:

**Personal Development**

- Read.
- Study system design.
- Journal.

**Fitness**

- Gym.
- Running.
- Swimming.

Users can create multiple routines on the premium plan.

### Routine management

Users should be able to:

- Create routines.
- Rename routines.
- Change routine descriptions or appearance, if supported by the existing design.
- Delete routines.
- Archive routines.
- Add activities to routines.
- Edit activities.
- Pause or archive individual activities.
- Reorder routines and activities.

Free users can create only one routine.

There is no restriction on the number of activities inside that routine.

### Activity recurrence

Every activity supports:

| Recurrence        | Example                 | Expected behavior                                 |
| ----------------- | ----------------------- | ------------------------------------------------- |
| Daily             | Reading                 | Appears every day                                 |
| Selected weekdays | Gym on Mon, Wed, Sat    | Appears only on those days                        |
| N times per week  | Gym 3x/week             | Available throughout the week until target is met |
| Weekly            | Clean room every week   | Appears once per configured weekly period         |
| Monthly           | Review finances monthly | Appears once per configured monthly period        |
| Custom            | User-defined recurrence | Follows configured recurrence rules               |

Custom recurrence should be implemented only after the standard recurrence types work reliably.

### Flexible weekly recurrence

Example: Gym 3 times per week.

The activity should remain visible throughout the week until the target is achieved.

Display:

- `0/3 completed`
- `1/3 completed`
- `2/3 completed`
- `3/3 completed`

Once the target is achieved, the activity is considered completed for that week.

It should not require the user to specify which three days they will attend.

### Fixed weekday recurrence

Example: Gym on Monday, Wednesday, and Saturday.

The activity should appear only on those days.

Each scheduled occurrence should have its own completion state.

Missing a scheduled day should not silently carry the activity forward.

### Recurrence rules and historical data

A routine activity definition and its completion history must be separate concepts.

Never store only a boolean such as `is_completed` on the activity.

Maintain historical completion records so that:

- Daily activities can be completed independently each day.
- Weekly activities can be evaluated for each week.
- Changes to recurrence do not erase previous history.
- Archived activities remain visible in historical statistics.
- Statistics are calculated from actual completion records.

Recommended default semantics:

- Week starts Monday.
- Weekly periods use calendar weeks, Monday through Sunday.
- Monthly periods use calendar months.
- The user's timezone determines period boundaries.
- A new period is calculated dynamically; do not depend on a midnight cron job.
- Missed routine occurrences are recorded as missed for historical reporting, not automatically carried into the next period.

These should be centralized in the recurrence engine, not duplicated across frontend components.

## 3.3 Tasks

Tasks are separate from routines.

They are individual action items and have equal importance on the Today dashboard.

### Task categories

Three primary buckets:

1. Today
2. Tomorrow
3. Someday

Do not introduce a fourth primary bucket for backlog.

Task labels/categories (e.g. Work, Personal), shown in the Stitch mockups, are **not** part of V1.

### Task properties

A task should support:

- Title.
- Optional description.
- Status: pending or completed.
- Due date, optional.
- Due time, optional.
- Manually selected bucket, when there is no due date.
- Priority: low, normal or high (default normal). *Added in Phase 1 to match the Stitch design.*
- Creation timestamp.
- Completion timestamp.
- User ID.

### Task behavior

**Today**

- Tasks intended for the current day.
- Unfinished tasks from previous days are identified as backlog.

**Tomorrow**

- Tasks intended for the following day.

**Someday**

- Tasks without a specific date or immediate commitment.

### Automatic movement

Tasks with a date should be positioned according to their date.

Examples:

- A task due tomorrow appears in Tomorrow.
- A task due today appears in Today.
- A task due in the future appears according to its due date.
- A task whose due date has passed and remains unfinished becomes backlog.

Tasks without a due date remain in the manually selected bucket.

Important implementation rule:

Do not physically move task records between database tables or overwrite their original dates at midnight.

The displayed bucket should be derived from the task's date, user timezone, and completion state.

### Backlog

Backlog is a flag or filter, not a separate task category.

An unfinished task that has passed its due date should be identifiable as backlog.

Users should be able to:

- See backlog tasks.
- Complete them.
- Reschedule them.
- Move them to Someday when appropriate.

Preserve the original due date when rescheduling, using an appropriate updated due date field or change history.

## 3.4 Today dashboard

The Today page is the primary screen.

It should display:

1. Current date and greeting.
2. Daily progress summary.
3. Today's routines and activities.
4. Today's tasks.
5. Backlog indicator.
6. Quick-add actions.

Routines and tasks must have equal visual prominence.

Users should be able to complete an activity or task without opening another page.

The dashboard should not become an analytics dashboard.

## 3.5 Statistics

Statistics are a premium feature.

### Free plan

- Basic daily execution.
- Completion feedback within the active routine.
- No routine-specific historical analytics.

### Premium plan

- Individual routine statistics.
- Activity completion history.
- Weekly completion rates.
- Monthly completion rates.
- Streaks where meaningful.
- Historical trends.
- Routine-level comparisons.
- Overall execution summaries.

Statistics must be calculated from historical records.

Do not rely on the current checkbox state to generate historical statistics.

Avoid treating unplanned days as failed completions for flexible N-times-per-week activities.

## 3.6 Subscription and feature access

Two tiers:

### Free

- One routine.
- Unlimited activities within that routine.
- All recurrence types.
- Full task management.
- Today, Tomorrow, Someday.
- Backlog.
- Basic completion tracking.

### Premium

- Multiple routines.
- Routine-specific statistics.
- Historical analytics.
- Additional premium insights.

Implement feature access through a centralized entitlement system.

Do not scatter checks such as `if premium` throughout the frontend and backend.

The initial release does not need payment integration.

Build the entitlement structure first, then add actual billing after the core application works.

---

# 4. UX and Design Requirements

## 4.1 Existing Stitch design

Use the existing Stitch project as the design source of truth.

Do not redesign the product from scratch.

Preserve:

- Warm off-white background: `#F9FAF6`.
- Forest green primary color: `#245341`.
- Inter/Geist-style typography.
- Minimal borders and shadows.
- Rounded corners.
- Generous whitespace.
- Subtle accents.
- Clean, uncluttered layouts.

The design should feel closer to Things 3, Linear, and Apple Reminders than a conventional enterprise dashboard.

## 4.2 Main navigation

Primary navigation:

1. Today
2. Tasks
3. Routines
4. Statistics

Settings should be accessible separately through a profile or settings menu.

## 4.3 Responsive behavior

Design for:

- Mobile: approximately 390px width.
- Desktop: approximately 1440px width.
- Tablet: intermediate responsive layouts.

Mobile should not be a compressed desktop design.

Use appropriate mobile navigation, spacing, touch targets, and stacked layouts.

## 4.4 Screens

The initial application should include:

1. Authentication.
2. Today dashboard.
3. Task management.
4. Routine management.
5. Statistics.
6. Settings/profile.
7. Subscription/upgrade state.

Keep the original screen design wherever possible. Extend existing components instead of creating inconsistent replacements.

---

# 5. Data Model

The following is the recommended starting schema. The implementation may refine it, but must preserve the separation between definitions, occurrences, and completions.

## 5.1 Users

`users`

- id
- name
- email
- password_hash
- timezone
- created_at
- updated_at

## 5.2 Subscriptions

`subscriptions`

- id
- user_id
- plan
- status
- provider
- provider_subscription_id
- current_period_start
- current_period_end
- created_at
- updated_at

For the initial version, plan and entitlement status can be managed internally.

## 5.3 Routines

`routines`

- id
- user_id
- name
- description
- sort_order
- archived_at
- created_at
- updated_at

## 5.4 Routine activities

`routine_activities`

- id
- routine_id
- user_id
- name
- description
- recurrence_type
- recurrence_config (JSONB)
- sort_order
- is_active
- archived_at
- created_at
- updated_at

`recurrence_config` examples:

Daily:

```
{}
```

Selected weekdays:

```
{
  "weekdays": [1, 3, 6]
}
```

Three times per week:

```
{
  "target_count": 3
}
```

Weekly:

```
{
  "interval": 1
}
```

Monthly:

```
{
  "interval": 1
}
```

Use a consistent weekday convention and document it.

## 5.5 Routine occurrences

`routine_occurrences`

- id
- activity_id
- user_id
- period_start
- period_end
- scheduled_date (nullable)
- status
- created_at
- updated_at

This represents an expected activity within a recurrence period.

For flexible weekly recurrence, use a weekly period-level target rather than inventing fixed scheduled days.

For fixed weekday recurrence, each scheduled date gets its own occurrence.

Use unique constraints to prevent duplicate occurrences.

## 5.6 Routine completions

`routine_completions`

- id
- occurrence_id
- activity_id
- user_id
- completed_at
- completion_date
- created_at

Maintain actual completion records separately.

Use transactions to prevent duplicate completion actions.

For flexible weekly activities, enforce the target count at the application/business logic level and protect concurrent completion requests.

## 5.7 Tasks

`tasks`

- id
- user_id
- title
- description
- status
- manual_bucket
- due_at
- due_date
- completed_at
- priority
- sort_order
- created_at
- updated_at
- archived_at

Use a clear distinction between date-only deadlines and timestamp-based deadlines.

Do not store multiple conflicting sources of truth for the same deadline.

The implementation should define how date-only tasks and timestamped tasks are evaluated.

## 5.8 Task history

`task_events`

- id
- task_id
- user_id
- event_type
- previous_value (JSONB)
- new_value (JSONB)
- created_at

Track meaningful events such as:

- Task completed.
- Task reopened.
- Task rescheduled.
- Task moved between manual buckets.

This provides a reliable history without overcomplicating the initial task model.

## 5.9 Important database rules

- Use UUID primary keys.
- Store timestamps in UTC.
- Store user timezone as an IANA timezone identifier.
- Use PostgreSQL transactions for completion operations.
- Add indexes on user IDs, due dates, activity IDs, and period boundaries.
- Add appropriate unique constraints.
- Enforce ownership checks on every user-owned resource.
- Use Alembic migrations.
- Never hard-delete historical completion data through ordinary UI operations.

---

# 6. Backend Architecture

Organize FastAPI into modules.

```
apps/api/
  app/
    main.py
    core/
      config.py
      security.py
      database.py
      exceptions.py
    modules/
      auth/
      users/
      routines/
      routine_activities/
      recurrence/
      routine_execution/
      tasks/
      statistics/
      subscriptions/
    common/
      dependencies.py
      pagination.py
      schemas.py
  tests/
  alembic/
  pyproject.toml
```

Keep business logic outside API route handlers.

For example:

- Routes handle HTTP requests and responses.
- Services implement business rules.
- Repositories or data-access modules handle database queries.
- Schemas validate requests and responses.
- Models represent database entities.

Do not put recurrence logic in React components.

Do not duplicate business logic between frontend and backend.

## 6.1 API conventions

Use REST APIs under:

```
/api/v1/
```

Examples:

```
POST   /auth/register
POST   /auth/login
POST   /auth/logout
GET    /users/me

GET    /routines
POST   /routines
PATCH  /routines/{routine_id}
DELETE /routines/{routine_id}

GET    /routines/{routine_id}/activities
POST   /routines/{routine_id}/activities
PATCH  /activities/{activity_id}
DELETE /activities/{activity_id}

GET    /today
GET    /tasks
POST   /tasks
PATCH  /tasks/{task_id}
POST   /tasks/{task_id}/complete

POST   /activities/{activity_id}/complete
GET    /statistics/overview
GET    /statistics/routines/{routine_id}
```

Use consistent response structures, validation errors, pagination, and HTTP status codes.

---

# 7. Development Phases

Build the project in the following order.

Each phase should be completed, tested, and committed before starting the next phase.

## Phase 0 — Project setup and technical foundation

**Goal:** Establish a clean repository and development environment.

### Tasks

1. Create GitHub repository.
2. Set up a pnpm workspace or a simple monorepo.
3. Create frontend and backend applications.
4. Configure TypeScript and Python environments.
5. Configure environment variables.
6. Set up PostgreSQL locally through Docker Compose.
7. Configure SQLAlchemy.
8. Configure Alembic.
9. Set up linting and formatting.
10. Add README with local setup instructions.
11. Add `.env.example` files.
12. Set up Git branching and commit conventions.

Suggested structure:

```
pulse/
  apps/
    web/
    api/
  packages/
    shared/
  docker-compose.yml
  README.md
```

Keep the initial monorepo simple. Do not add a worker application yet.

### Completion criteria

- Frontend starts locally.
- Backend starts locally.
- Database starts locally.
- Backend connects to PostgreSQL.
- Alembic can run a migration.
- Both applications have basic health checks.
- Repository setup is documented.

### AI coder prompt

> Set up the Pulse monorepo according to the technical architecture in the PRD. Create a Next.js TypeScript frontend and a Python FastAPI backend. Configure PostgreSQL with Docker Compose, SQLAlchemy 2.0, Alembic, environment management, linting, formatting, and basic health endpoints. Do not implement product features yet. Keep the architecture modular and avoid unnecessary dependencies. Ensure both applications run locally and document all setup instructions.

---

## Phase 1 — Database foundation and backend architecture

**Goal:** Establish the database schema and backend conventions.

### Tasks

1. Configure SQLAlchemy models.
2. Create the initial database migration.
3. Create database session management.
4. Implement common API response/error handling.
5. Configure application settings.
6. Add structured logging.
7. Add request validation.
8. Add pagination utilities.
9. Create module structure.
10. Add database integration tests.

Create models for:

- Users.
- Subscriptions.
- Routines.
- Routine activities.
- Routine occurrences.
- Routine completions.
- Tasks.
- Task events.

Do not implement all business behavior yet.

### Completion criteria

- All tables can be created through Alembic.
- Relationships work correctly.
- Constraints and indexes exist.
- Database transactions work.
- Tests verify basic database operations.

### AI coder prompt

> Implement the initial Pulse database architecture from the PRD. Create SQLAlchemy models, relationships, constraints, indexes, database session management, and Alembic migrations. Follow the separation between routine definitions, occurrences, and completions. Tasks must remain independent from routines. Add database integration tests. Do not implement frontend functionality or complex business logic yet.

---

## Phase 2 — Authentication and user management

**Goal:** Make Pulse a secure multi-user application.

### Tasks

1. User registration.
2. Password hashing using Argon2id.
3. Login.
4. Logout.
5. Access token generation.
6. Refresh token handling and rotation.
7. Secure session management.
8. Current-user dependency.
9. Password reset flow.
10. Email verification.
11. User profile endpoint.
12. User timezone management.
13. Authentication tests.

Use secure HttpOnly cookies for browser authentication where appropriate.

Apply rate limiting to authentication endpoints.

Ensure refresh tokens can be revoked and rotated.

### Completion criteria

- Users can register and log in.
- Passwords are never stored in plaintext.
- Protected routes reject unauthenticated requests.
- Users cannot access another user's resources.
- Token expiry and logout work.
- Authentication tests pass.

### AI coder prompt

> Implement authentication and user management for Pulse using FastAPI. Support registration, login, logout, secure password hashing with Argon2id, access tokens, refresh token rotation, password reset, email verification, and user profile management. Use secure browser session handling and protect all user-owned resources. Add rate limiting and comprehensive authentication tests. Do not begin routines or tasks yet.

---

## Phase 3 — Frontend foundation and design implementation

**Goal:** Recreate the existing Stitch design in a functioning Next.js application.

### Tasks

1. Initialize Next.js.
2. Configure Tailwind CSS.
3. Install and configure shadcn/ui.
4. Configure Lucide icons.
5. Establish design tokens.
6. Implement global typography.
7. Implement shared layout.
8. Implement responsive navigation.
9. Implement reusable buttons, inputs, cards, dialogs, and dropdowns.
10. Implement loading, empty, and error states.
11. Implement authentication screens.
12. Implement protected routes.
13. Connect authentication APIs.

### Screens to implement

- Login.
- Registration.
- Forgot password.
- Today.
- Tasks.
- Routines.
- Statistics.
- Settings.

At this point, focus on visual fidelity and reusable structure. Some screens may use temporary mock data.

### Design constraints

- Reuse the existing Stitch designs.
- Preserve existing color tokens.
- Avoid unnecessary new components.
- Maintain mobile and desktop layouts.
- Do not redesign the product.

### Completion criteria

- Main screens visually match the Stitch reference.
- Navigation works.
- Authentication flow works.
- Layout is responsive.
- Shared components are reusable.
- No major UI duplication.

### AI coder prompt

> Implement the Pulse frontend using Next.js, TypeScript, Tailwind CSS, shadcn/ui, and Lucide. Use the existing Stitch project and design system as the source of truth. Preserve its layout, color palette, typography, spacing, and visual direction. Build the shared layout, navigation, authentication screens, and all primary page structures. Use mock data for screens whose APIs are not ready. Prioritize responsive behavior at 390px mobile and 1440px desktop. Do not redesign or introduce unrelated features.

---

## Phase 4 — Routine management

**Goal:** Implement routine and activity CRUD operations.

### Tasks

1. Create routine API endpoints.
2. Create routine service layer.
3. Implement routine creation.
4. Implement routine editing.
5. Implement routine deletion and archiving.
6. Implement activity creation.
7. Implement activity editing.
8. Implement activity archiving.
9. Implement activity ordering.
10. Implement recurrence configuration validation.
11. Implement free-tier routine limit.
12. Add authorization checks.
13. Add API and integration tests.
14. Connect frontend routine screens.

### Completion criteria

- Users can create and manage routines.
- Users can create unlimited activities within their allowed routines.
- Free users cannot create a second active routine.
- Archived routines do not count as active routines.
- Activities retain their historical data.
- All operations enforce ownership.

### AI coder prompt

> Implement routine and routine-activity management according to the Pulse PRD. Add CRUD endpoints, service-layer business logic, validation, authorization, sorting, archiving, and free-tier entitlement checks. Support the recurrence configuration schema, but do not implement recurrence execution yet. Connect the frontend routine-management screen to the real API. Add tests for ownership, limits, validation, and CRUD behavior.

---

## Phase 5 — Recurrence engine and routine execution

**Goal:** Implement the most important business logic in Pulse.

This phase deserves particular attention. Do not let the AI coder implement recurrence as a collection of frontend checkbox conditions.

### Tasks

1. Build a centralized recurrence engine.
2. Implement daily recurrence.
3. Implement selected weekdays.
4. Implement N-times-per-week recurrence.
5. Implement weekly recurrence.
6. Implement monthly recurrence.
7. Implement custom recurrence after standard types work.
8. Implement user-timezone-aware period calculation.
9. Implement occurrence generation or deterministic occurrence resolution.
10. Implement routine completion.
11. Implement routine reopening or correction.
12. Prevent duplicate completions.
13. Handle concurrent completion requests.
14. Preserve historical records.
15. Implement missed-occurrence evaluation.
16. Add comprehensive recurrence tests.

### Core recurrence scenarios to test

**Daily**

- Activity appears every day.
- Completing it today does not complete tomorrow's occurrence.

**Selected weekdays**

- Activity appears only on configured days.
- Completion is associated with the correct scheduled date.

**Three times per week**

- Activity remains visible until the target is reached.
- Progress displays correctly.
- Once the target is met, it is complete for the week.
- Counter resets for the next calendar week.

**Weekly**

- One occurrence per weekly period.

**Monthly**

- One occurrence per monthly period.

**Timezone**

- A user in one timezone should not have their day reset according to UTC midnight.
- Day and week boundaries must be calculated consistently.

### Important implementation decisions

- Monday is the start of the week.
- Use the user's IANA timezone.
- Store timestamps in UTC.
- Calculate periods dynamically.
- Never depend on a cron job to reset checkboxes.
- Never delete previous completion records.
- Make completion operations transactional.
- Use database uniqueness constraints where applicable.

### Completion criteria

- All standard recurrence types work.
- Period boundaries work across timezone changes and daylight-saving transitions.
- Completion history persists.
- Concurrent requests do not create duplicate completions.
- All recurrence test cases pass.

### AI coder prompt

> Implement the Pulse recurrence engine and routine execution system. This is a critical business-logic component. Follow the PRD's separation between activity definitions, routine occurrences, and completion records. Support daily, selected weekdays, flexible N-times-per-week, weekly, and monthly recurrence. Use Monday-based calendar weeks and the user's IANA timezone. Make period calculations deterministic and independent of cron jobs. Preserve history when recurrence definitions change. Add comprehensive unit, integration, timezone, boundary, and concurrency tests. Do not implement recurrence calculations in the frontend.

---

## Phase 6 — Task management

**Goal:** Implement independent task management and automatic bucket behavior.

### Tasks

1. Implement task creation.
2. Implement task editing.
3. Implement task deletion and archiving.
4. Implement task completion.
5. Implement task reopening.
6. Implement Today, Tomorrow, and Someday buckets.
7. Implement date-only tasks.
8. Implement timestamped tasks.
9. Implement automatic bucket derivation.
10. Implement overdue/backlog identification.
11. Implement rescheduling.
12. Implement task event history.
13. Add sorting and filtering.
14. Connect frontend task management.
15. Add tests for date and timezone behavior.

### Critical task scenarios

- Undated task in Someday remains in Someday.
- Undated task in Tomorrow remains there until manually moved.
- A task with tomorrow's due date appears in Tomorrow.
- A task with today's due date appears in Today.
- An unfinished task with a past due date becomes backlog.
- Completing a task removes it from pending task views.
- Rescheduling updates its due date without erasing the original event history.

Do not use a scheduled job to physically move tasks at midnight.

### Completion criteria

- All three buckets work.
- Automatic date-based placement works.
- Backlog works.
- Manual bucket behavior works for undated tasks.
- Task history is preserved.
- Task operations are isolated by user.

### AI coder prompt

> Implement Pulse task management based on the PRD. Tasks are independent from routines and must support Today, Tomorrow, and Someday. Implement date-only and timestamped deadlines, automatic bucket derivation, backlog identification, completion, reopening, rescheduling, and task event history. Do not physically move database records at midnight. Preserve the distinction between manually assigned buckets and date-derived buckets. Add thorough tests for dates, timezones, overdue tasks, and user ownership. Connect the task-management frontend to the real API.

---

## Phase 7 — Today dashboard integration

**Goal:** Bring routines and tasks together into the primary daily experience.

### Tasks

1. Implement the Today aggregation API.
2. Retrieve today's routine activities.
3. Retrieve flexible weekly progress.
4. Retrieve today's tasks.
5. Retrieve overdue/backlog indicators.
6. Implement dashboard progress calculations.
7. Implement quick completion.
8. Implement quick-add task.
9. Implement quick-add routine activity where appropriate.
10. Implement loading and empty states.
11. Optimize API calls.
12. Connect all dashboard interactions.

### Completion criteria

- Today displays the correct routine activities.
- Today displays the correct tasks.
- Routines and tasks have equal visual importance.
- Completion updates the UI promptly.
- Weekly recurrence progress is accurate.
- Backlog is visible without becoming a fourth bucket.
- Mobile dashboard is easy to use.

### AI coder prompt

> Implement the Pulse Today dashboard and aggregation API. Combine routine execution data and task data into a single daily view. Show today's routine activities, flexible weekly progress, today's tasks, and backlog indicators. Routines and tasks must have equal prominence. Support quick completion and task creation. Keep business logic in the backend and use TanStack Query for frontend data synchronization. Preserve the existing Stitch design.

---

## Phase 8 — Statistics and premium entitlements

**Goal:** Introduce premium functionality and historical insights.

### Tasks

1. Implement subscription/entitlement service.
2. Define free and premium capabilities centrally.
3. Implement premium route authorization.
4. Implement routine completion statistics.
5. Implement activity-level statistics.
6. Implement weekly summaries.
7. Implement monthly summaries.
8. Implement streak calculations where appropriate.
9. Implement historical trends.
10. Implement frontend upgrade states.
11. Implement premium-only UI states.
12. Add tests for free and premium users.

### Statistical rules

- Calculate from historical completion records.
- Do not count an unplanned day as a failure for flexible N-times-per-week activities.
- Use recurrence periods when calculating completion rates.
- Do not include archived activities in current active routine views.
- Preserve archived activities in historical reports.
- Avoid displaying misleading statistics when there is insufficient history.

### Completion criteria

- Free users cannot access premium analytics.
- Premium users can view routine-specific statistics.
- Statistics match the underlying completion records.
- Entitlements are enforced by the backend, not just hidden in the frontend.

### AI coder prompt

> Implement Pulse's statistics and entitlement system. Support free and premium tiers as defined in the PRD. Build a centralized entitlement service and enforce premium restrictions on the backend. Implement routine and activity statistics using historical completion records and recurrence-aware calculations. Support weekly and monthly summaries, completion rates, and meaningful streaks. Add tests for both tiers and ensure historical records remain accurate when routines or recurrence configurations change. Do not implement payment processing yet.

---

## Phase 9 — Settings and account management

**Goal:** Complete user account controls.

### Tasks

1. Profile management.
2. Timezone settings.
3. Password changes.
4. Account logout.
5. Account deletion.
6. Subscription status display.
7. Theme preference if supported by the existing design.
8. Confirmation dialogs for destructive actions.
9. Settings API tests.
10. Frontend integration.

### Completion criteria

- Users can manage their accounts.
- Timezone changes correctly affect future recurrence calculations.
- Account deletion handles associated data appropriately.
- Settings work on mobile and desktop.

### AI coder prompt

> Implement Pulse account settings and profile management. Support profile updates, timezone changes, password changes, logout, account deletion, and subscription status. Ensure timezone changes do not rewrite historical completion timestamps. Add confirmation flows for destructive operations and comprehensive backend and frontend tests.

---

## Phase 10 — Testing, security, and quality assurance

**Goal:** Make Pulse reliable before public deployment.

### Backend testing

- Unit tests for recurrence engine.
- Authentication tests.
- Authorization tests.
- Task lifecycle tests.
- Routine execution tests.
- Entitlement tests.
- Database integration tests.
- Concurrent completion tests.
- Timezone and date-boundary tests.

### Frontend testing

- Authentication flows.
- Navigation.
- Routine creation.
- Activity completion.
- Task creation.
- Task movement.
- Backlog behavior.
- Statistics access.
- Responsive layouts.

### Security checks

- Password hashing.
- Token rotation and revocation.
- Secure cookies.
- Input validation.
- User ownership checks.
- SQL injection prevention through ORM usage.
- Rate limiting.
- CORS configuration.
- Environment secret management.
- Authorization on every protected endpoint.

### Performance checks

- Avoid N+1 queries.
- Add required indexes.
- Paginate historical data.
- Avoid unnecessary dashboard API calls.
- Check mobile rendering performance.

### Completion criteria

- Critical user flows pass end-to-end tests.
- No cross-user data leakage.
- No major security issues.
- No known recurrence or task date-boundary bugs.
- No critical responsive layout issues.

### AI coder prompt

> Perform a full QA and security pass on Pulse. Review the implementation against the PRD. Add missing backend unit tests, integration tests, frontend component tests, and Playwright end-to-end tests. Pay special attention to authentication, cross-user access, recurrence boundaries, concurrent completion, task backlog, premium access, and timezone handling. Fix actual defects rather than rewriting working code. Report remaining risks and test coverage.

---

## Phase 11 — Production deployment

**Goal:** Deploy Pulse with a reliable production environment.

### Tasks

1. Create production environment variables.
2. Create Neon production PostgreSQL database.
3. Deploy FastAPI to Google Cloud Run.
4. Deploy Next.js to Vercel.
5. Configure CORS.
6. Configure frontend API base URL.
7. Configure domain and DNS.
8. Configure HTTPS.
9. Run production database migrations.
10. Configure email delivery.
11. Configure error monitoring.
12. Configure GitHub Actions.
13. Configure database backups.
14. Configure GCP billing alerts.
15. Test production authentication.
16. Test production task and routine flows.
17. Verify mobile experience.

### Deployment architecture

```
GitHub
  |
  +---- Frontend deployment
  |       |
  |       v
  |     Vercel
  |
  +---- Backend deployment
          |
          v
      Google Cloud Run
          |
          v
      Neon PostgreSQL
```

Cloud Run may scale to zero on its free allowance. Expect occasional cold starts.

### Completion criteria

- Production frontend is accessible.
- Production backend is accessible.
- Database connection is secure.
- Migrations work.
- Authentication works.
- Main user journeys work in production.
- Monitoring and backups are configured.

### AI coder prompt

> Prepare Pulse for production deployment. Configure the Next.js frontend for Vercel and the FastAPI backend for Google Cloud Run. Use Neon PostgreSQL for production data. Add production environment configuration, secure CORS, health checks, database migrations, GitHub Actions CI/CD, logging, and error monitoring. Do not expose secrets in source control. Document deployment and rollback procedures. Verify all major application flows in production.

---

## Phase 12 — Post-launch improvements

Do not build these before the core application is stable.

Potential improvements:

1. Premium payment integration.
2. Email reminders.
3. Push notifications.
4. PWA installation.
5. Data export.
6. Weekly review.
7. Calendar visualization.
8. Redis caching if performance requires it.
9. Background job processing if reminders require it.
10. Additional recurrence patterns based on actual user needs.

Avoid adding features just because they are technically possible.

---

# 8. Recommended API Ownership

Keep the API contracts consistent across phases.

| Module            | Responsibility                               |
| ----------------- | -------------------------------------------- |
| Auth              | Registration, login, logout, sessions        |
| Users             | Profile, timezone, preferences               |
| Routines          | Routine CRUD and archiving                   |
| Activities        | Recurrence configuration and activity CRUD   |
| Recurrence        | Period calculation and occurrence resolution |
| Routine execution | Completion and historical records            |
| Tasks             | CRUD, buckets, deadlines, backlog            |
| Statistics        | Historical aggregation and reporting         |
| Subscriptions     | Plans and entitlements                       |

The Today endpoint should aggregate data from routines, routine execution, and tasks.

Do not make the frontend independently reconstruct the entire recurrence engine.

---

# 9. Global Engineering Rules for the AI Coder

These rules apply to every phase.

## Architecture

- Follow the existing architecture.
- Do not introduce microservices.
- Keep business logic in backend service layers.
- Use database transactions for multi-step state changes.
- Keep frontend components focused and reusable.
- Avoid unnecessary abstractions.

## Data integrity

- Never discard completion history during resets.
- Never use a boolean on a recurring activity as the entire completion model.
- Never physically move tasks at midnight.
- Never use server-local time for user-facing recurrence.
- Never trust frontend entitlement checks.
- Always validate resource ownership.

## Development workflow

For every phase:

1. Inspect the existing codebase.
2. Read the PRD.
3. Identify the relevant existing modules.
4. Implement only the requested phase.
5. Write tests.
6. Run linting and type checks.
7. Run all relevant tests.
8. Fix regressions.
9. Update documentation.
10. Summarize changed files and decisions.
11. Commit the completed phase.

Do not silently change product requirements.

If a requirement is ambiguous, identify it and ask before making a consequential architectural decision.

Do not rewrite existing working modules merely to match personal coding preferences.

---

# 10. Development Order and Milestones

| Milestone       | Phases | Deliverable                               |
| --------------- | ------ | ----------------------------------------- |
| Foundation      | 0–2    | Working project, database, authentication |
| UI              | 3      | Complete responsive frontend shell        |
| Core data       | 4      | Routine management                        |
| Core logic      | 5      | Recurrence and execution engine           |
| Task system     | 6      | Full task management                      |
| Main experience | 7      | Functional Today dashboard                |
| Premium         | 8      | Statistics and entitlements               |
| Account         | 9      | Settings                                  |
| Quality         | 10     | Tested and secure application             |
| Launch          | 11     | Production deployment                     |
| Growth          | 12     | Optional enhancements                     |

The most important milestones are Phases 5, 6, and 7. These form the actual product. A beautiful interface is not sufficient if recurrence and task lifecycle behavior are unreliable.

---

# 11. Definition of Done — Pulse V1

Pulse V1 is ready when a user can:

1. Register and log in.
2. Create their first routine.
3. Add multiple recurring activities.
4. Configure daily, weekday, flexible weekly, weekly, and monthly recurrence.
5. Complete activities and retain historical records.
6. Create independent tasks.
7. Organize tasks into Today, Tomorrow, and Someday.
8. Have dated tasks appear in the correct bucket automatically.
9. Identify and manage backlog.
10. See routines and tasks together on Today.
11. Use the app comfortably on mobile and desktop.
12. Access premium statistics when entitled.
13. Change their timezone without corrupting history.
14. Use the deployed application reliably.

The initial release does not need payment integration, notifications, AI features, collaboration, or complex analytics.

---

# 12. Final Instructions for Using an AI Coder

Do not paste the entire PRD into Cursor and ask it to build the entire application in one shot.

Use this workflow:

**Step 1:** Put this PRD in the repository as `docs/PRD.md`.

**Step 2:** Put the original Stitch assets and design system in `docs/design/`.

**Step 3:** Start with Phase 0.

**Step 4:** Once Phase 0 passes its completion criteria, move to Phase 1.

**Step 5:** Continue sequentially through the phases.

**Step 6:** For each phase, ask the AI coder to inspect the existing implementation before changing it.

**Step 7:** Review the implementation and test results before accepting the phase.

**Step 8:** Commit after every completed phase.

**Step 9:** Keep the PRD updated when an actual product decision changes.

## Reusable instruction to prepend to every phase prompt

> You are implementing Pulse, a personal productivity application. The complete product requirements are in `docs/PRD.md`, and the original UI references are in `docs/design/`.
>
> Before making changes, inspect the repository and understand the current implementation. Follow the established architecture and existing design system.
>
> Implement only the phase requested. Do not skip ahead or introduce unrelated functionality.
>
> Write tests for all new business logic. Run the relevant tests, linting, and type checks before declaring the work complete.
>
> Preserve existing functionality. Do not make destructive schema or architectural changes without explaining the reason.
>
> At the end, provide:
>
> - What was implemented.
> - Files created or modified.
> - Database migrations added.
> - Tests executed and their results.
> - Any unresolved issues.
> - The exact next step in the development plan.

**The guiding principle: build a reliable execution engine first, then build the polished productivity experience around it.**
