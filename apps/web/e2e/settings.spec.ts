import { type Browser, expect, type Page, test } from "@playwright/test";

import { apiPost, E2E_PASSWORD, signUp } from "./helpers";

async function signInElsewhere(browser: Browser, email: string, password: string) {
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto("/login");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  return { context, page };
}

async function todayDate(page: Page): Promise<string> {
  return ((await (await page.request.get("/api/v1/today")).json()) as { date: string }).date;
}

test("change password: wrong current is rejected, other devices are signed out", async ({
  page,
  browser,
}) => {
  const email = await signUp(page);
  const other = await signInElsewhere(browser, email, E2E_PASSWORD);
  await other.page.waitForURL("**/today");

  await page.goto("/settings");
  const form = page.getByRole("form", { name: "Change password" });
  await form.getByLabel("Current password").fill("not-my-password");
  await form.getByLabel("New password", { exact: true }).fill("a-new-passphrase");
  await form.getByLabel("Confirm new password").fill("a-new-passphrase");
  await form.getByRole("button", { name: "Change password" }).click();
  await expect(form.getByText("Your current password is incorrect.")).toBeVisible();

  await form.getByLabel("Current password").fill(E2E_PASSWORD);
  await form.getByRole("button", { name: "Change password" }).click();
  await expect(page.getByText("Password changed")).toBeVisible();
  await expect(form.getByLabel("Current password")).toHaveValue("");

  // This browser stays signed in; the other device is sent to sign-in.
  await page.goto("/today");
  await expect(page).toHaveURL(/\/today$/);
  await other.page.goto("/today");
  await expect(other.page).toHaveURL(/\/login/);
  await other.context.close();

  // Only the new password works now.
  const oldLogin = await signInElsewhere(browser, email, E2E_PASSWORD);
  await expect(oldLogin.page.getByText("Incorrect email or password.")).toBeVisible();
  await oldLogin.context.close();
  const newLogin = await signInElsewhere(browser, email, "a-new-passphrase");
  await newLogin.page.waitForURL("**/today");
  await newLogin.context.close();
});

test("changing timezone moves today for every screen", async ({ page }) => {
  await signUp(page);
  await page.goto("/settings");
  // UTC+14 and UTC-11 are always on different calendar dates.
  await page.getByLabel("Timezone").selectOption("Pacific/Kiritimati");
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("Profile saved")).toBeVisible();
  const east = await todayDate(page);

  await page.getByLabel("Timezone").selectOption("Pacific/Pago_Pago");
  await page.getByRole("button", { name: "Save changes" }).click();
  // The server's "today" follows the saved timezone: a day earlier in UTC-11.
  // (25 hours apart, so 1 or 2 calendar days earlier.)
  await expect.poll(async () => Date.parse(await todayDate(page))).toBeLessThan(Date.parse(east));
  await page.reload();
  await expect(page.getByLabel("Timezone")).toHaveValue("Pacific/Pago_Pago");
});

test("delete account: needs the password, then removes everything", async ({ page, browser }) => {
  const email = await signUp(page);
  await apiPost(page, "/tasks", { title: "Pay rent", schedule: "today" });

  await page.goto("/settings");
  await page.getByRole("button", { name: "Delete account" }).click();
  const dialog = page.getByRole("alertdialog");
  await expect(dialog.getByRole("button", { name: "Delete permanently" })).toBeDisabled();
  await dialog.getByLabel("Password").fill("not-my-password");
  await dialog.getByRole("button", { name: "Delete permanently" }).click();
  await expect(dialog.getByText("That password is incorrect.")).toBeVisible();

  // Cancelling keeps the account.
  await dialog.getByRole("button", { name: "Cancel" }).click();
  await page.goto("/today");
  await expect(page.getByText("Pay rent")).toBeVisible();

  await page.goto("/settings");
  await page.getByRole("button", { name: "Delete account" }).click();
  await dialog.getByLabel("Password").fill(E2E_PASSWORD);
  await dialog.getByRole("button", { name: "Delete permanently" }).click();
  await page.waitForURL("**/login?account=deleted");
  await expect(page.getByText("Your account and all of its data were deleted.")).toBeVisible();
  await page.goto("/today");
  await expect(page).toHaveURL(/\/login/);

  const again = await signInElsewhere(browser, email, E2E_PASSWORD);
  await expect(again.page.getByText("Incorrect email or password.")).toBeVisible();
  await again.context.close();
});
