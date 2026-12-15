import { expect, type Page, test } from "@playwright/test";

const SCREENS = [
  { path: "/today", heading: /^Good (morning|afternoon|evening)/ },
  { path: "/tasks", heading: "Tasks" },
  { path: "/routines", heading: "Routines" },
  { path: "/statistics", heading: "Statistics" },
  { path: "/settings", heading: "Settings" },
];

async function signUp(page: Page) {
  await page.goto("/signup");
  await page.getByLabel("Full name").fill("Claire Bennett");
  await page
    .getByLabel("Email")
    .fill(`e2e-${Date.now()}-${Math.random().toString(36).slice(2, 8)}@example.com`);
  await page.getByLabel("Password").fill("correct-horse-1");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.waitForURL("**/today");
}

test("signed-out visitors are sent to sign-in", async ({ page }) => {
  await page.goto("/tasks");
  await expect(page).toHaveURL(/\/login\?next=%2Ftasks$/);
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
});

test("login form validates before calling the API", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("Enter a valid email address.")).toBeVisible();
  await expect(page.getByText("Enter your password.")).toBeVisible();
});

test("wrong password shows the API error", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill("nobody@example.com");
  await page.getByLabel("Password").fill("not-the-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("Incorrect email or password.")).toBeVisible();
});

test("sign up, visit every screen, sign out", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (msg) => msg.type() === "error" && errors.push(msg.text()));

  await signUp(page);
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Claire");

  for (const screen of SCREENS) {
    await page.goto(screen.path);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(screen.heading);
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth - window.innerWidth,
    );
    expect(overflow, `${screen.path} overflows horizontally`).toBeLessThanOrEqual(0);
  }

  // Signed-in users skip the auth pages.
  await page.goto("/login");
  await expect(page).toHaveURL(/\/today$/);

  await page.goto("/settings");
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await page.waitForURL("**/login");
  await page.goto("/today");
  await expect(page).toHaveURL(/\/login/);

  expect(errors).toEqual([]);
});

test("profile changes persist", async ({ page }) => {
  await signUp(page);
  await page.goto("/settings");
  await page.getByLabel("Name", { exact: true }).fill("Claire B.");
  await page.getByLabel("Timezone").selectOption("Europe/Berlin");
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("Profile saved")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Name", { exact: true })).toHaveValue("Claire B.");
  await expect(page.getByLabel("Timezone")).toHaveValue("Europe/Berlin");
});

test("today: complete a routine activity and quick-add a task", async ({ page }) => {
  await signUp(page);
  const first = page.getByRole("checkbox").first();
  const before = await first.getAttribute("aria-checked");
  await first.click();
  await expect(first).toHaveAttribute("aria-checked", before === "true" ? "false" : "true");

  await page.getByLabel("Add a task for today").fill("Buy stamps");
  await page.getByLabel("Add a task for today").press("Enter");
  await expect(page.getByText("Buy stamps")).toBeVisible();
});
