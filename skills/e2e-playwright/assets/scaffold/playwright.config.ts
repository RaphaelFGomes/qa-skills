import { existsSync } from 'node:fs';
import { defineConfig, devices } from '@playwright/test';
import { storageStatePath } from './tests/e2e/support/auth';

// Local runs read the git-ignored .env (copy .env.example). CI sets the same variables as secrets.
if (existsSync('.env')) process.loadEnvFile('.env');

export default defineConfig({
  testDir: 'tests/e2e',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 2 : 0,
  failOnFlakyTests: !!process.env.CI, // a test that only passes on retry still fails CI
  reporter: process.env.CI ? [['failures'], ['html', { open: 'never' }]] : [['list'], ['html']],
  use: {
    baseURL: process.env.BASE_URL,
    testIdAttribute: 'data-testid', // PLACEHOLDER: the test-id attribute the app's elements carry
    trace: 'retain-on-failure-and-retries',
    reducedMotion: 'reduce', // apps that honour prefers-reduced-motion skip their animations
  },
  projects: [
    { name: 'setup', testMatch: /.*\.setup\.ts/ },
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'], storageState: storageStatePath('shopper') },
      dependencies: ['setup'],
    },
  ],
});
