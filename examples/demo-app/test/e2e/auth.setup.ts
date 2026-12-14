import { test as setup } from '@playwright/test';
import fixture from './data/auth.json' with { type: 'json' };
import { AccountsApi } from './support/api/accounts';
import { newApiContext } from './support/api/client';
import { requireEnv } from './support/env';

const { data } = fixture;

// Signs in once per role through the API and saves the session (the `sid` cookie) as storage state.
setup('authenticate as member', async () => {
  const request = await newApiContext();
  await new AccountsApi(request).postLogin(data.scope.member.email, requireEnv('DEMO_MEMBER_PASSWORD'));
  await request.storageState({ path: 'playwright/.auth/member.json' });
  await request.dispose();
});

setup('authenticate as librarian', async () => {
  const request = await newApiContext();
  await new AccountsApi(request).postLogin(data.scope.librarian.email, requireEnv('DEMO_LIBRARIAN_PASSWORD'));
  await request.storageState({ path: 'playwright/.auth/librarian.json' });
  await request.dispose();
});
