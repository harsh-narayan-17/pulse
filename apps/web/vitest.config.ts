import { fileURLToPath } from "node:url";

import { defineConfig } from "vitest/config";

// Unit tests for client-side logic (no browser). End-to-end flows live in e2e/.
export default defineConfig({
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  esbuild: { jsx: "automatic" },
  test: {
    include: ["src/**/*.test.ts"],
    environment: "node",
    // Run as if the browser were far from UTC, so date code that leaks the local
    // timezone fails here.
    env: { TZ: "Pacific/Honolulu" },
  },
});
