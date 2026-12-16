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

/** Call the API as the signed-in page (shares its cookies; Origin satisfies the CSRF check). */
export async function apiPost<T = unknown>(page: Page, path: string, data: unknown): Promise<T> {
  const origin = new URL(page.url()).origin;
  const response = await page.request.post(`/api/v1${path}`, { data, headers: { Origin: origin } });
  if (!response.ok()) throw new Error(`${path}: ${response.status()} ${await response.text()}`);
  return (await response.json()) as T;
}
