import { resolve } from "node:path";
import { defineConfig, devices } from "@playwright/test";

const backend = resolve(process.cwd(), "../backend");
const python = "/Library/Frameworks/Python.framework/Versions/3.15/bin/python3";
const backendUrl = "http://127.0.0.1:18331";
const frontendUrl = "http://127.0.0.1:18332";
const e2eDatabase = "/tmp/chatter-box-phase11-e2e.sqlite";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  reporter: "list",
  outputDir: "./test-results",
  use: {
    baseURL: frontendUrl,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
  webServer: [
    {
      command: `${python} -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 18331`,
      cwd: backend,
      url: `${backendUrl}/api/health`,
      reuseExistingServer: false,
      timeout: 60_000,
      env: {
        ...process.env,
        PYTHONPATH: `${resolve(backend, ".venv/lib/python3.15/site-packages")}:${backend}`,
        APP_ENV: "test",
        GEMINI_API_KEY: " ",
        DATABASE_URL: `sqlite:///${e2eDatabase}`,
        DATA_DIR: "/tmp/chatter-box-phase11-e2e-data",
      },
    },
    {
      command: "npm run dev -- --hostname 127.0.0.1 --port 18332",
      url: frontendUrl,
      reuseExistingServer: false,
      timeout: 120_000,
      env: { ...process.env, BACKEND_URL: backendUrl },
    },
  ],
  metadata: { axeCorePath: resolve(process.cwd(), "node_modules/axe-core/axe.min.js") },
});
