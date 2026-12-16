import type { Page } from "@playwright/test";

/** Register a fresh user through the UI; ends on /today. */
export async function signUp(page: Page) {
  await page.goto("/signup");
  await page.getByLabel("Full name").fill("Claire Bennett");
  await page
    .getByLabel("Email")
    .fill(`e2e-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.com`);
  await page.getByLabel("Password").fill("correct-horse-1");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.waitForURL("**/today");
}
