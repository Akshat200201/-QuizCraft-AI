import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end tests run against a real backend + database with the deterministic
 * stub AI provider (no Gemini key or network needed), on ports separate from the
 * dev servers. Prerequisites: Postgres running and migrated (scripts/db.ps1 start;
 * alembic upgrade head) and `npm run build` done.
 */
const BACKEND_PORT = 8001;
const FRONTEND_PORT = 3100;
const isWindows = process.platform === "win32";
const uvicorn = isWindows ? ".venv\\Scripts\\uvicorn.exe" : ".venv/bin/uvicorn";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  timeout: 90_000,
  expect: { timeout: 15_000 },
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"]],
  use: {
    baseURL: `http://127.0.0.1:${FRONTEND_PORT}`,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: `${uvicorn} app.main:app --host 127.0.0.1 --port ${BACKEND_PORT}`,
      cwd: "../backend",
      url: `http://127.0.0.1:${BACKEND_PORT}/health/live`,
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
      env: { AI_PROVIDER: "stub", APP_ENV: "development", RATE_LIMIT_ENABLED: "false" },
    },
    {
      command: `npx next start --hostname 127.0.0.1 --port ${FRONTEND_PORT}`,
      url: `http://127.0.0.1:${FRONTEND_PORT}/api/health`,
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
      env: { BACKEND_INTERNAL_URL: `http://127.0.0.1:${BACKEND_PORT}` },
    },
  ],
});
