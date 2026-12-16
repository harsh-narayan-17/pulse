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
