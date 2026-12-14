import { defineConfig, devices } from '@playwright/test';

// The app runs outside Playwright: CI starts it (with DEMO_TEST_MODE=1) and exports BASE_URL (and
// API_URL for the api project) before the tests, so there is no webServer here.
export default defineConfig({
  testDir: 'test/e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  failOnFlakyTests: !!process.env.CI, // a test that only passes on retry still fails CI
  reporter: process.env.CI
    ? [['list'], ['html', { open: 'never' }], ['json', { outputFile: 'test-results/results.json' }]]
    : 'html',
  use: {
    baseURL: process.env.BASE_URL,
    testIdAttribute: 'data-testid',
    trace: 'retain-on-failure-and-retries',
  },
  projects: [
    { name: 'setup', testMatch: /.*\.setup\.ts/ },
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'], storageState: 'playwright/.auth/member.json' },
      dependencies: ['setup'],
    },
    {
      // API tests, no browser. Only `--project=api` runs them (`default: false`), so `playwright test`
      // still runs the E2E projects alone: the API suite has a CI job and an app of its own.
      name: 'api',
      testDir: 'test/api',
      default: false,
      use: { baseURL: process.env.API_URL }, // ends with '/', and request paths have no leading slash
    },
  ],
});
