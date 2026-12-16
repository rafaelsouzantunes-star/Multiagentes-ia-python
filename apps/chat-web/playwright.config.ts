import { defineConfig, devices } from "@playwright/test";

// Smoke e2e contra a stack em execução (docker compose up): http://localhost:8080 por padrão.
export default defineConfig({
  testDir: "./tests/e2e",
  timeout: 120_000,
  expect: { timeout: 90_000 },
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: process.env.CHAT_WEB_URL ?? "http://localhost:8080",
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
});
