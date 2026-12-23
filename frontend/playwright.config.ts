import { defineConfig, devices } from '@playwright/test'

/**
 * End-to-end configuration.
 *
 * These tests drive the real browser against the real API with the real
 * trained models -- `QDT_ADAPTERS=real`. That is the whole point of the layer.
 * Every other layer in TESTING.md can pass while the assembled application is
 * broken, and twice now a defect was found by looking at the running page and
 * by nothing else: the report panel contradicting the twin beside it
 * (Milestone 7), and the README describing a project that did not exist
 * (Milestone 8). This layer is the one that looks.
 *
 * Two servers, both started here so a run is reproducible from a clean shell.
 * `reuseExistingServer` is deliberately on outside CI: a developer almost
 * always has Vite already running, and killing it to run a test is the kind of
 * friction that stops tests from being run at all.
 */

const SERVE_PYTHON = 'D:/qdt/envs/qdt-serve/Scripts/python.exe'

export default defineConfig({
  testDir: './e2e',
  //: Model inference on CPU is the slow step; the default 30s is not enough
  //: for a cold first segmentation.
  timeout: 90_000,
  expect: { timeout: 20_000 },
  //: One worker. The backend writes to a single SQLite file and the tests
  //: assert on what is recorded there; parallel uploads would interleave.
  workers: 1,
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['github'], ['list']] : [['list']],

  use: {
    baseURL: 'http://localhost:5173',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },

  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],

  webServer: [
    {
      command: `${SERVE_PYTHON} -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --log-level warning`,
      cwd: '../backend',
      url: 'http://127.0.0.1:8000/api/health',
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
      env: {
        QDT_ADAPTERS: 'real',
        QDT_MODEL_DIR: 'D:/qdt/models',
      },
    },
    {
      command: 'npm run dev',
      url: 'http://localhost:5173',
      reuseExistingServer: !process.env.CI,
      timeout: 60_000,
    },
  ],
})
