import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  workers: 1,
  fullyParallel: false,
  retries: 0,
  use: {
    baseURL: 'http://127.0.0.1:5173',
    headless: true,
    trace: 'on',
    screenshot: 'on',
    video: 'on',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
  webServer: [
    {
      command:
        'test -x ../e2e/.tmp/backend-venv/bin/uvicorn || (python -m venv ../e2e/.tmp/backend-venv && ../e2e/.tmp/backend-venv/bin/python -m pip install -r requirements.txt) && ../e2e/.tmp/backend-venv/bin/uvicorn api.main:app --host 127.0.0.1 --port 8000',
      cwd: '../backend',
      url: 'http://127.0.0.1:8000/api/health',
      reuseExistingServer: false,
      timeout: 180000,
    },
    {
      command: 'test -d node_modules || npm ci; npm run dev -- --port 5173',
      cwd: '../frontend',
      url: 'http://127.0.0.1:5173',
      reuseExistingServer: false,
      timeout: 180000,
    },
  ],
});
