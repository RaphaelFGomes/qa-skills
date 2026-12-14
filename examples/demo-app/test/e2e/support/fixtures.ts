import { test as base, expect } from '@playwright/test';
import { AccountsApi, type Member } from './api/accounts';
import { newApiContext } from './api/client';
import { LoansApi } from './api/loans';
import { requireEnv } from './env';
import { Librarian } from './librarian';
import { TestMember, uniqueEmail, type MemberSeed, type MemberSeeds } from './members';
import { BookPage } from './pages/book-page';
import { CatalogPage } from './pages/catalog-page';
import { LibraryPage } from './pages/library-page';
import { LoansPage } from './pages/loans-page';

type TestOptions = {
  /** Who `member` and `otherMember` are, from the spec's data: `test.use({ memberSeeds: data.seed.members })`. */
  memberSeeds: MemberSeeds;
};

type TestFixtures = {
  libraryPage: LibraryPage;
  catalogPage: CatalogPage;
  bookPage: BookPage;
  loansPage: LoansPage;
  /** A member of the test's own, signed in in the browser. After the test, its loans are returned and the account deleted. */
  member: TestMember;
  /** A second member of the test's own, through the API only. Cleaned up the same way. */
  otherMember: TestMember;
};

type WorkerFixtures = {
  /** The librarian's API client (API_TOKEN_LIBRARIAN). */
  librarian: Librarian;
};

/**
 * The seeded members are shared and the tests run in parallel, so a test that borrows, renews,
 * returns or builds up fines works with a member of its own. The librarian creates it with a unique
 * email and the members' password from DEMO_MEMBER_PASSWORD.
 */
async function postTestMember(librarian: Librarian, seed: MemberSeed | undefined): Promise<Member> {
  if (!seed) throw new Error('This test needs a member: add it to seed.members in the spec data and test.use() it.');
  const password = requireEnv('DEMO_MEMBER_PASSWORD');
  return librarian.accounts.postMember({ name: seed.name, email: uniqueEmail(seed.email), password });
}

/** Returns what the member still has on loan (an account with loans can't be deleted), then deletes it. */
async function deleteTestMember(librarian: Librarian, member: TestMember): Promise<void> {
  for (const loan of await member.loans.getLoans()) await member.loans.postLoanReturn(loan.id);
  await librarian.accounts.deleteMember(member.account.id);
}

export const test = base.extend<TestOptions & TestFixtures, WorkerFixtures>({
  memberSeeds: [{}, { option: true }],

  libraryPage: async ({ page }, use) => {
    await use(new LibraryPage(page));
  },
  catalogPage: async ({ page }, use) => {
    await use(new CatalogPage(page));
  },
  bookPage: async ({ page }, use) => {
    await use(new BookPage(page));
  },
  loansPage: async ({ page }, use) => {
    await use(new LoansPage(page));
  },

  member: async ({ memberSeeds, librarian, context }, use) => {
    const account = await postTestMember(librarian, memberSeeds.member);
    // The browser starts as the default member (the project's storage state): sign it in as this one.
    // POST /api/auth/login on the context's request sets the `sid` cookie the pages use.
    await context.clearCookies();
    const { token } = await new AccountsApi(context.request).postLogin(account.email, requireEnv('DEMO_MEMBER_PASSWORD'));
    const request = await newApiContext(token);
    const member = new TestMember(account, new LoansApi(request));
    await use(member);
    await deleteTestMember(librarian, member);
    await request.dispose();
  },

  otherMember: async ({ memberSeeds, librarian }, use) => {
    const account = await postTestMember(librarian, memberSeeds.otherMember);
    const signIn = await newApiContext();
    const { token } = await new AccountsApi(signIn).postLogin(account.email, requireEnv('DEMO_MEMBER_PASSWORD'));
    await signIn.dispose();
    const request = await newApiContext(token);
    const otherMember = new TestMember(account, new LoansApi(request));
    await use(otherMember);
    await deleteTestMember(librarian, otherMember);
    await request.dispose();
  },

  librarian: [
    async ({}, use) => {
      const request = await newApiContext(requireEnv('API_TOKEN_LIBRARIAN'));
      await use(new Librarian(new AccountsApi(request), new LoansApi(request)));
      await request.dispose();
    },
    { scope: 'worker' },
  ],
});

export { expect };
