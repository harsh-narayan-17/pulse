import { expect, type Page, test } from "@playwright/test";

import { apiPost, signUp } from "./helpers";

function row(page: Page, title: string) {
  return page.locator("li").filter({ has: page.getByRole("button", { name: `Edit "${title}"` }) });
}

async function addTask(page: Page, title: string) {
  await page.getByLabel("Task title").fill(title);
  await page.getByLabel("Task title").press("Enter");
  await expect(row(page, title)).toBeVisible();
}

test("tasks are placed, edited, completed and removed on the real API", async ({ page }) => {
  await signUp(page);
  await page.goto("/tasks");
  await expect(page.getByText("Nothing scheduled for today")).toBeVisible();

  // Today (default tab), then a timed high-priority task for tomorrow via Details.
  await addTask(page, "Buy stamps");
  await addTask(page, "Call dentist");
  await page.getByRole("button", { name: "Details" }).click();
  await page.getByLabel("Schedule", { exact: true }).selectOption("tomorrow");
  await page.getByLabel("Optional time").fill("09:30");
  await page.getByLabel("Priority").selectOption("high");
  await page.getByLabel("Task title").fill("Q4 review");
  await page.getByLabel("Task title").press("Enter");
  await expect(page.getByLabel("Task title")).toHaveValue("");
  await expect(row(page, "Q4 review")).toBeHidden(); // it's tomorrow's

  await page.getByRole("tab", { name: "TOMORROW" }).click();
  await expect(row(page, "Q4 review")).toContainText("09:30 AM");
  await page.getByRole("tab", { name: "TODAY" }).click();

  // Reorder, and it sticks after a reload. Phones use a compact menu per row.
  if (test.info().project.name === "mobile") {
    await page.getByRole("button", { name: 'Reorder "Call dentist"' }).click();
    await page.getByRole("menuitem", { name: "Move up" }).click();
  } else {
    await page.getByRole("button", { name: "Move up" }).nth(1).click();
  }
  await expect(page.locator("li").first()).toContainText("Call dentist");
  await page.reload();
  await expect(page.locator("li").first()).toContainText("Call dentist");

  // Complete; persisted.
  await page.getByRole("checkbox", { name: 'Mark "Buy stamps" done' }).click();
  await page.reload();
  await expect(page.getByRole("checkbox", { name: 'Mark "Buy stamps" not done' })).toBeVisible();

  // Edit: rename and park in Someday.
  await page.getByRole("button", { name: 'Edit "Call dentist"' }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Title").fill("Call the dentist");
  await dialog.getByLabel("Schedule", { exact: true }).selectOption("someday");
  await dialog.getByRole("button", { name: "Save" }).click();
  await expect(dialog).toBeHidden();
  await expect(row(page, "Call the dentist")).toBeHidden();
  await page.getByRole("tab", { name: "SOMEDAY" }).click();
  await expect(row(page, "Call the dentist")).toBeVisible();

  // Move it back to today from Someday.
  await row(page, "Call the dentist").getByRole("button", { name: "Today" }).click();
  await expect(row(page, "Call the dentist")).toBeHidden();
  await page.getByRole("tab", { name: "TODAY" }).click();
  await expect(row(page, "Call the dentist")).toBeVisible();

  // Delete with Undo.
  await page.getByRole("button", { name: 'Delete "Call the dentist"' }).click();
  await expect(row(page, "Call the dentist")).toBeHidden();
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(row(page, "Call the dentist")).toBeVisible();
});

test("overdue tasks show as backlog and can be rescheduled", async ({ page }) => {
  await signUp(page);
  await apiPost(page, "/tasks", { title: "Submit tax documents", due_date: "2020-01-15" });

  await page.goto("/today");
  await expect(page.getByText("1 in backlog")).toBeVisible();
  await expect(page.getByText("Backlog · Due Jan 15")).toBeVisible();

  await page.goto("/tasks");
  await expect(page.getByRole("button", { name: "Backlog (1)" })).toBeVisible();
  const backlog = page.locator("section", { has: page.getByRole("heading", { name: "Backlog" }) });
  await backlog.getByRole("button", { name: "Today" }).click();
  await expect(page.getByRole("button", { name: /^Backlog/ })).toBeHidden();
  await expect(row(page, "Submit tax documents")).toBeVisible();
});

test("today's task list is live", async ({ page }) => {
  await signUp(page);
  await page.getByLabel("Add a task for today").fill("Pick up groceries");
  await page.getByLabel("Add a task for today").press("Enter");
  await expect(page.getByText("Pick up groceries")).toBeVisible();
  await page.getByRole("checkbox", { name: 'Mark "Pick up groceries" done' }).click();
  await page.reload();
  await expect(
    page.getByRole("checkbox", { name: 'Mark "Pick up groceries" not done' }),
  ).toBeVisible();
  await expect(page.getByText("1 / 1 tasks")).toBeVisible();
});
