import { expect, type Page, test } from "@playwright/test";

import { apiPost, signUp } from "./helpers";

function activity(page: Page, name: string) {
  return page.getByRole("checkbox", { name: new RegExp(`^${name}\\b`) });
}

test("routine activities are tracked on Today and persist", async ({ page }) => {
  await signUp(page);
  const routines = page
    .getByRole("region", { name: "Today's routines" })
    .or(page.locator("section", { has: page.getByRole("heading", { name: "Today's routines" }) }));
  await expect(routines.getByText("Create your first routine")).toBeVisible();

  const routine = await apiPost<{ id: string }>(page, "/routines", { name: "Evenings" });
  for (const body of [
    { name: "Read", recurrence: { type: "daily" } },
    { name: "Gym", recurrence: { type: "times_per_week", target_count: 3 } },
    { name: "Clean room", recurrence: { type: "weekly" } },
  ]) {
    await apiPost(page, `/routines/${routine.id}/activities`, body);
  }
  await page.reload();

  const read = activity(page, "Read");
  await expect(read).toHaveAttribute("aria-checked", "false");
  await expect(routines.getByText("0/3 today")).toBeVisible();

  // Complete, and it survives a reload (it's recorded on the server).
  await read.click();
  await expect(read).toHaveAttribute("aria-checked", "true");
  await expect(routines.getByText("1/3 today")).toBeVisible();
  await page.reload();
  await expect(activity(page, "Read")).toHaveAttribute("aria-checked", "true");

  // Undo.
  await activity(page, "Read").click();
  await expect(activity(page, "Read")).toHaveAttribute("aria-checked", "false");
  await page.reload();
  await expect(activity(page, "Read")).toHaveAttribute("aria-checked", "false");

  // Flexible weekly goal: progress counts up, the target comes from the server.
  await expect(routines.getByText(/^0\/\d completed this week$/)).toBeVisible();
  await activity(page, "Gym").click();
  await expect(routines.getByText(/^1\/\d completed this week$/)).toBeVisible();

  // Weekly activity: done once for the week.
  await activity(page, "Clean room").click();
  await expect(activity(page, "Clean room")).toHaveAttribute("aria-checked", "true");

  // Quick-add a daily activity from Today.
  await page.getByLabel("Add daily activity to Evenings").fill("Stretch");
  await page.getByLabel("Add daily activity to Evenings").press("Enter");
  await expect(activity(page, "Stretch")).toHaveAttribute("aria-checked", "false");
  await expect(routines.getByText(/\/4 today$/)).toBeVisible();
});

test("Today loads in one request and keeps routines and tasks in step", async ({ page }) => {
  await signUp(page);
  const routine = await apiPost<{ id: string }>(page, "/routines", { name: "Mornings" });
  await apiPost(page, `/routines/${routine.id}/activities`, {
    name: "Swim",
    // Scheduled on a weekday that isn't today, so nothing from this routine is due.
    recurrence: { type: "weekdays", weekdays: [((new Date().getDay() + 1) % 7) + 1] },
  });
  await apiPost(page, "/tasks", { title: "Overdue report", due_date: "2020-03-02" });
  await apiPost(page, "/tasks", { title: "Water plants", schedule: "today" });

  const calls: string[] = [];
  page.on("request", (r) => {
    const url = new URL(r.url());
    if (url.pathname.startsWith("/api/v1/") && r.method() === "GET") calls.push(url.pathname);
  });
  await page.goto("/today");
  const progress = page.getByRole("region", { name: "Daily progress" });
  await expect(progress).toContainText("0 / 2 tasks");
  await expect(progress).toContainText("1 in backlog");
  await expect(page.getByText("Tomorrow")).toBeVisible();
  // Routines, tasks, counts and the quick-add target all come from GET /today.
  expect(calls.filter((c) => c !== "/api/v1/users/me")).toEqual(["/api/v1/today"]);

  // Quick-add works even when nothing in the routine is due today.
  await expect(page.getByLabel("Add daily activity to Mornings")).toBeVisible();

  // Completing a task updates the shared progress right away.
  await page.getByRole("checkbox", { name: 'Mark "Water plants" done' }).click();
  await expect(progress).toContainText("1 / 2 tasks");

  // Rescheduling the backlog task to tomorrow moves it and updates both counts.
  await page.getByRole("button", { name: 'Reschedule "Overdue report"' }).click();
  await expect(page.getByRole("menuitem", { name: "Someday" })).toBeVisible();
  await page.getByRole("menuitem", { name: "Tomorrow" }).click();
  await expect(page.getByText("Overdue report")).toBeHidden();
  await expect(progress).toContainText("Nothing overdue");
  await expect(page.getByText("1 scheduled")).toBeVisible();

  // A task added on the Tasks screen shows up on Today without a reload.
  await page.goto("/tasks");
  await page.getByLabel("Task title").fill("Call mum");
  await page.getByLabel("Task title").press("Enter");
  await expect(page.getByRole("button", { name: 'Edit "Call mum"' })).toBeVisible();
  await page.getByRole("link", { name: "Today" }).first().click();
  // Production builds keep the previous page mounted (hidden) for instant back.
  await expect(page.getByText("Call mum").filter({ visible: true })).toBeVisible();
  await expect(progress).toContainText("1 / 2 tasks");
});
