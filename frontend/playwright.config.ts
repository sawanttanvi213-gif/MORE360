import { defineConfig } from "@playwright/test";

const origin = process.env.E2E_BASE_URL ?? "http://localhost:3000";

/** Runs against the app on :3000 and the API on :8000. The setup step rebuilds the demonstration workspace first. */
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 15_000 },
  fullyParallel: true,
  workers: process.env.CI ? 2 : 3,
  reporter: [["list"], ["json", { outputFile: "test-results/results.json" }]],
  // The simple view has its own tests. Everything else checks the full view.
  use: { storageState: { cookies: [], origins: [{ origin, localStorage: [{ name: "more360-view", value: "full" }] }] }, actionTimeout: 10_000, baseURL: origin, viewport: { width: 1440, height: 900 }, trace: "retain-on-failure", launchOptions: { executablePath: process.env.E2E_BROWSER || undefined } },
  // E2E_FOCUS=1 checks the default demonstration, which holds only the focus areas. The other tests need `seed --reset --all-departments`.
  projects: process.env.E2E_FOCUS ? [{ name: "focus", testMatch: /focus\.spec\.ts/ }] : [
    { name: "setup", testMatch: /setup\.ts/ },
    { name: "read", testMatch: /(navigation|accessibility|branding|simple)\.spec\.ts/, dependencies: ["setup"] },
    { name: "change", testMatch: /(demo|workflows)\.spec\.ts/, dependencies: ["read"], fullyParallel: false, workers: 1 },
  ],
});
