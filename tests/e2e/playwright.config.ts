import { defineConfig, devices } from "@playwright/test";

// Local runs may use the installed Chrome (PW_CHANNEL=chrome) to avoid a browser download;
// CI installs Playwright's bundled Chromium. The backend runs with the simulated WhatsApp transport.
const channel = process.env.PW_CHANNEL || undefined;
// One id per run, inherited by every worker: the paired-card counter in helpers.ts is shared through it.
process.env.E2E_RUN_ID ??= String(Date.now());
const webOrigin = "http://127.0.0.1:5180";
const databaseUrl =
  process.env.E2E_DATABASE_URL ?? "postgres://sallimha:sallimha-local-only@127.0.0.1:55432/sallimha_e2e";

export default defineConfig({
  testDir: ".",
  timeout: 90_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: [["list"], ["html", { open: "never" }]],
  use: { baseURL: webOrigin, trace: "retain-on-failure", channel },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], channel, viewport: { width: 1280, height: 900 } } },
    { name: "mobile", use: { ...devices["Pixel 7"], channel, viewport: { width: 360, height: 800 } } },
  ],
  webServer: [
    {
      command: "../../scripts/run-local-backend.sh",
      url: "http://127.0.0.1:8100/readyz",
      // A booking form id makes the front desk use the WhatsApp Flow path; the simulator answers it (SIMULATED).
      // A synthetic public number for the customer page's WhatsApp button.
      env: { DATABASE_URL: databaseUrl, SALLIMHA_ENV: "test", WHATSAPP_BOOKING_FLOW_ID: "1000000000000001",
        WHATSAPP_DISPLAY_NUMBER: "+966500000999" },
      reuseExistingServer: process.env.E2E_REUSE === "1",
      timeout: 180_000,
    },
    {
      command: "npm run build && npm run preview",
      cwd: "../../apps/web",
      // The tests play the customer through the development simulator, so this build includes the dev tools.
      env: { VITE_SALLIMHA_DEV_TOOLS: "1" },
      url: webOrigin,
      reuseExistingServer: process.env.E2E_REUSE === "1",
      timeout: 180_000,
    },
  ],
});
