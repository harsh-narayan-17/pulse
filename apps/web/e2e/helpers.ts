import type { Page } from "@playwright/test";

export const E2E_PASSWORD = "correct-horse-1";

/** Register a fresh user through the UI; ends on /today. Returns the email used. */
export async function signUp(page: Page): Promise<string> {
  const email = `e2e-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.com`;
  await page.goto("/signup");
  await page.getByLabel("Full name").fill("Claire Bennett");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(E2E_PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await page.waitForURL("**/today");
  return email;
}

/** Call the API as the signed-in page (shares its cookies; Origin satisfies the CSRF check). */
export async function apiPost<T = unknown>(page: Page, path: string, data: unknown): Promise<T> {
  const origin = new URL(page.url()).origin;
  const response = await page.request.post(`/api/v1${path}`, { data, headers: { Origin: origin } });
  if (!response.ok()) throw new Error(`${path}: ${response.status()} ${await response.text()}`);
  return (await response.json()) as T;
}
