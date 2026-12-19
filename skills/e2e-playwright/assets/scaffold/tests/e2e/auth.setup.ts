import { test as setup, expect } from '@playwright/test';
import { roles, storageStatePath } from './support/auth';
import { requireEnv } from './support/env';

// Signs in once per role, before every other project, and saves the browser state the specs reuse.
for (const role of roles) {
  setup(`authenticate as ${role}`, async ({ request }) => {
    const prefix = `E2E_${role.toUpperCase()}`;
    // PLACEHOLDER: the app's login endpoint and body. Without an API login, sign in through the UI.
    const res = await request.post('/api/auth/login', {
      data: { email: requireEnv(`${prefix}_EMAIL`), password: requireEnv(`${prefix}_PASSWORD`) },
    });
    expect(res.ok()).toBe(true);
    await request.storageState({ path: storageStatePath(role) });
  });
}
