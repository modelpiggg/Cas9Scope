import { defineConfig } from '@playwright/test';

const apiPort = process.env.CAS9SCOPE_API_PORT ?? '8000';
const frontendPort = process.env.CAS9SCOPE_FRONTEND_PORT ?? '5173';
const frontendCommand = process.env.CAS9SCOPE_FRONTEND_COMMAND ?? `npm run dev -- --port ${frontendPort}`;
const reuseExistingServer = process.env.CAS9SCOPE_REUSE_SERVERS === '1';
const outputDir = process.env.CAS9SCOPE_PLAYWRIGHT_OUTPUT_DIR ?? '../artifacts/molstar-e2e';

export default defineConfig({
  testDir: './e2e',
  timeout: 120_000,
  expect: { timeout: 25_000 },
  reporter: [
    ['list'],
    ['./e2e/reporters/diagnostic-reporter.cjs', {
      outputFile: process.env.CAS9SCOPE_REPORTER_JSONL ?? '../artifacts/playwright-runner.jsonl',
    }],
  ],
  use: {
    baseURL: `http://127.0.0.1:${frontendPort}`,
    browserName: 'chromium',
    channel: 'msedge',
    viewport: { width: 1600, height: 1050 },
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
    // Let Edge use the host's supported WebGL renderer. Forcing SwiftShader
    // made all Mol* rendering software-only even when hardware acceleration
    // was available, adding avoidable CPU pressure to multi-structure flows.
    launchOptions: { args: ['--enable-webgl'] },
  },
  outputDir,
  webServer: [
    { command: `.\\.venv\\Scripts\\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port ${apiPort}`, cwd: '..', url: `http://127.0.0.1:${apiPort}/api/health`, reuseExistingServer, timeout: 60_000 },
    { command: frontendCommand, cwd: '.', url: `http://127.0.0.1:${frontendPort}/dev/molstar`, reuseExistingServer, timeout: 60_000 },
  ],
});
