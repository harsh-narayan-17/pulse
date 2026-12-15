import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end smoke tests. They need the full stack running: Postgres (`pnpm db:up`),
 * the API on :8000 (`pnpm dev:api`) and the web app on :3000 (`pnpm dev:web`, or a
 * production build via `pnpm --filter web build && pnpm --filter web start`).
 */
export default defineConfig({
  testDir: "./e2e",
  fullyParallel: true,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
    trace: "retain-on-failure",
  },
  projects: [
    {
      name: "desktop",
      use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } },
    },
    {
      name: "mobile",
      use: { ...devices["Desktop Chrome"], viewport: { width: 390, height: 844 }, hasTouch: true },
    },
  ],
});
