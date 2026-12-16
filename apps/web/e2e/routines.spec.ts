import { expect, type Page, test } from "@playwright/test";

import { signUp } from "./helpers";

async function createRoutine(page: Page, name: string, label?: string) {
  await page.getByRole("button", { name: "New routine" }).first().click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Name").fill(name);
  if (label) await dialog.getByLabel("Label").fill(label);
  await dialog.getByRole("button", { name: "Create routine" }).click();
  await expect(page.getByRole("heading", { level: 2, name })).toBeVisible();
}

async function addActivity(
  page: Page,
  name: string,
  setup?: (dialog: ReturnType<Page["getByRole"]>) => Promise<void>,
) {
  await page.getByRole("button", { name: "Add activity" }).first().click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Activity name").fill(name);
  if (setup) await setup(dialog);
  await dialog.getByRole("button", { name: "Save activity" }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByText(name, { exact: true })).toBeVisible();
}

function row(page: Page, name: string) {
  return page.locator("li").filter({ has: page.getByText(name, { exact: true }) });
}

test("manage a routine and its activities", async ({ page }) => {
  await signUp(page);
  await page.goto("/routines");
  await expect(page.getByText("Create your first routine")).toBeVisible();

  await createRoutine(page, "Personal Development", "Growth");
  await expect(page.getByText("Growth")).toBeVisible();

  await addActivity(page, "Read 10 pages");
  await addActivity(page, "Gym", async (dialog) => {
    await dialog.getByLabel("Recurrence").selectOption("weekdays");
    await dialog.getByRole("button", { name: "Saturday" }).click(); // Mon, Wed, Fri + Sat
  });
  await expect(row(page, "Gym")).toContainText("Monday, Wednesday, Friday, Saturday");
  await addActivity(page, "Journal", async (dialog) => {
    await dialog.getByLabel("Recurrence").selectOption("times_per_week");
    await dialog.getByLabel("Times per week").selectOption("2");
  });
  await expect(row(page, "Journal")).toContainText("Twice per week");

  // Persisted on the server: survives a reload.
  await page.reload();
  await expect(page.getByText("3 activities")).toBeVisible();

  // Edit.
  await page.getByRole("button", { name: "Edit Read 10 pages" }).click();
  await page.getByRole("dialog").getByLabel("Activity name").fill("Read 20 pages");
  await page.getByRole("dialog").getByRole("button", { name: "Save activity" }).click();
  await expect(page.getByText("Read 20 pages", { exact: true })).toBeVisible();

  // Pause via the row menu.
  await page.getByRole("button", { name: "More actions for Journal" }).click();
  await page.getByRole("menuitem", { name: "Pause" }).click();
  await expect(row(page, "Journal")).toContainText("Paused");

  // Reorder: move Journal to the top.
  for (let i = 0; i < 2; i++) {
    await page.getByRole("button", { name: "More actions for Journal" }).click();
    await page.getByRole("menuitem", { name: "Move up" }).click();
  }
  await expect(page.locator("li").first()).toContainText("Journal");
  await page.reload();
  await expect(page.locator("li").first()).toContainText("Journal");

  // Archive, find it under "Show archived", restore.
  await page.getByRole("button", { name: "Archive Gym" }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Archive" }).click();
  await expect(page.getByText("Gym", { exact: true })).toBeHidden();
  await page.getByRole("button", { name: "Show archived" }).click();
  await expect(row(page, "Gym")).toContainText("Archived");
  await row(page, "Gym").getByRole("button", { name: "Restore" }).click();
  await expect(row(page, "Gym")).toContainText("Active");

  // Delete an untracked activity.
  await page.getByRole("button", { name: "More actions for Read 20 pages" }).click();
  await page.getByRole("menuitem", { name: "Delete activity" }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Delete" }).click();
  await expect(page.getByText("Read 20 pages", { exact: true })).toBeHidden();
});

test("free plan: one active routine, archiving frees the slot", async ({ page }) => {
  await signUp(page);
  await page.goto("/routines");
  await createRoutine(page, "Mornings");

  await page.getByRole("button", { name: "New routine" }).click();
  const upsell = page.getByRole("dialog");
  await expect(upsell.getByText("Create multiple routines")).toBeVisible();
  await upsell.getByRole("button", { name: "Stay on Free" }).click();

  await page.getByRole("button", { name: "Archive Mornings" }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Archive" }).click();
  await expect(page.getByText("Create your first routine")).toBeVisible();

  await createRoutine(page, "Evenings");

  // Restoring the archived one would exceed the plan.
  await page.getByRole("button", { name: "Show archived" }).click();
  const archived = page.locator("section").filter({ hasText: "Mornings" });
  await archived.getByRole("button", { name: "Restore" }).click();
  await expect(page.getByRole("dialog").getByText("Create multiple routines")).toBeVisible();
});
