import { test as base, expect, type APIRequestContext } from '@playwright/test';
import { ApiClient } from './api/client';
import type { Book, BookInput } from './api/types';
import { requireEnv } from './env';
import { cleanupBooks, createBooks } from './setup/catalog';
import { cleanupMember, createMember, type MemberSeeds, type TestMember } from './setup/members';

/** The API's default role (roles.default): the librarian creates the books and members the tests need. */
const DEFAULT_ROLE = 'librarian';

type TestOptions = {
  /** Who `member` and `otherMember` are, from the spec's data: `test.use({ memberSeeds: data.seed.members })`. */
  memberSeeds: MemberSeeds;
};

type ApiFixtures = {
  /** A client that sends this bearer token, or no credentials at all (null). Disposed after the test. */
  apiWithToken: (token: string | null) => Promise<ApiClient>;
  /** A client for a role, with its fixed token from API_TOKEN_<ROLE>, or for no credentials at all (null). */
  apiAs: (role: string | null) => Promise<ApiClient>;
  /** The client for the default role. */
  api: ApiClient;
  /** A member of the test's own, signed in. After the test, its loans are returned and the account deleted. */
  member: TestMember;
  /** A second member of the test's own, created and cleaned up the same way. */
  otherMember: TestMember;
  /** Creates books of the test's own (after removing what an aborted run left) and deletes them after the test. */
  seedBooks: (books: readonly BookInput[]) => Promise<Book[]>;
};

/**
 * The seeded members are shared and the tests run in parallel, so a test that borrows, renews, returns or
 * builds up fines works with members and books of its own, created through the API and removed after it.
 */
export const test = base.extend<TestOptions & ApiFixtures>({
  memberSeeds: [{}, { option: true }],

  apiWithToken: async ({ playwright, baseURL }, use) => {
    if (!baseURL) throw new Error("Set API_URL (the API's base URL, ending with '/') before running the API tests.");
    const contexts: APIRequestContext[] = [];
    await use(async (token) => {
      const request = await playwright.request.newContext({
        baseURL,
        extraHTTPHeaders: { Accept: 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      });
      contexts.push(request);
      return new ApiClient(request);
    });
    for (const request of contexts) await request.dispose();
  },

  apiAs: async ({ apiWithToken }, use) => {
    await use((role) => apiWithToken(role ? requireEnv(`API_TOKEN_${role.toUpperCase()}`) : null));
  },

  api: async ({ apiAs }, use) => {
    await use(await apiAs(DEFAULT_ROLE));
  },

  member: async ({ memberSeeds, api, apiAs, apiWithToken }, use) => {
    const { account, token } = await createMember(api, await apiAs(null), memberSeeds.member);
    await use({ account, api: await apiWithToken(token) });
    await cleanupMember(api, account);
  },

  otherMember: async ({ memberSeeds, api, apiAs, apiWithToken }, use) => {
    const { account, token } = await createMember(api, await apiAs(null), memberSeeds.otherMember);
    await use({ account, api: await apiWithToken(token) });
    await cleanupMember(api, account);
  },

  seedBooks: async ({ api }, use) => {
    const seeded: BookInput[] = [];
    await use(async (books) => {
      await cleanupBooks(api, books); // what an aborted run may have left, found by title and ISBN
      seeded.push(...books);
      return createBooks(api, books);
    });
    await cleanupBooks(api, seeded);
  },
});

export { expect };
