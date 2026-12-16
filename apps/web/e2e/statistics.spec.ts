import { expect, test } from "@playwright/test";

import { apiPost, signUp } from "./helpers";

test("free users get this week's summary; Premium unlocks history from real records", async ({
  page,
}) => {
  await signUp(page);
  const routine = await apiPost<{ id: string }>(page, "/routines", { name: "Evenings" });
  await apiPost(page, `/routines/${routine.id}/activities`, {
    name: "Read",
    recurrence: { type: "daily" },
  });
  await apiPost(page, `/routines/${routine.id}/activities`, {
    name: "Gym",
    recurrence: { type: "times_per_week", target_count: 3 },
  });

  // Free: the summary is live; history is gated in the API, not only in the UI.
  await page.goto("/statistics");
  await expect(page.getByText("History and trends are part of Premium")).toBeVisible();
  await expect(page.getByText("0 of 1 this week")).toBeVisible();
  const gated = await page.request.get("/api/v1/statistics");
  expect(gated.status()).toBe(403);
  expect((await gated.json()).error.code).toBe("premium_required");

  // Complete Read on Today: the summary follows.
  await page.goto("/today");
  await page.getByRole("checkbox", { name: /^Read\b/ }).click();
  await expect(page.getByRole("checkbox", { name: /^Read\b/ })).toHaveAttribute(
    "aria-checked",
    "true",
  );
  await page.goto("/statistics");
  await expect(page.getByText("1 of 1 this week")).toBeVisible();

  // Upgrade (development switch) from the Premium dialog.
  await page.getByRole("button", { name: "See Premium" }).click();
  await page.getByRole("button", { name: "Switch to Premium (dev)" }).click();
  await expect(page.getByText("Routine completion trend")).toBeVisible();
  await expect(page.getByRole("tab", { name: "Weekly" })).toBeVisible();

  // Numbers come from the records: Read done today, Gym's week still open.
  const analytics = page.locator("section", {
    has: page.getByRole("heading", { name: "Routine & activity analytics" }),
  });
  const readRow = analytics.getByRole("row", { name: /Read · Daily/ });
  await expect(readRow).toContainText("100%");
  await expect(readRow.getByRole("img", { name: /Done$/ })).toHaveCount(1);
  const gymRow = analytics.getByRole("row", { name: /Gym · 3 times per week/ });
  await expect(gymRow).toContainText("0/3 this week");
  await expect(analytics).toContainText("100% routine completion");

  await page.getByRole("tab", { name: "Monthly" }).click();
  await expect(page.getByText("Last 4 weeks").first()).toBeVisible();

  // Back to Free from Settings: Statistics is gated again.
  await page.goto("/settings");
  await expect(page.getByText("Pulse Premium")).toBeVisible();
  await page.getByRole("tab", { name: "Free" }).click();
  await expect(page.getByText("Switched to Free")).toBeVisible();
  await expect(page.getByText("1 of 1 active routine")).toBeVisible();
  await page.goto("/statistics");
  await expect(page.getByText("History and trends are part of Premium")).toBeVisible();
});
