import { randomUUID } from 'node:crypto';
import { expect } from '@playwright/test';
import type { ApiClient } from '../api/client';
import type { Member } from '../api/types';
import { requireEnv } from '../env';
import { listLoans } from './loans';

/** Who a test's member is: the payload of POST /api/members without the password, which comes from DEMO_MEMBER_PASSWORD. */
export type MemberSeed = { name: string; email: string };

/** The members a spec's tests create for themselves, from the spec's data file (`seed.members`). */
export type MemberSeeds = { member?: MemberSeed; otherMember?: MemberSeed };

/** A member a test created for itself, with a client signed in as that member. */
export type TestMember = { account: Member; api: ApiClient };

/**
 * `api-borrow@library.test` becomes `api-borrow-1a2b3c4d@library.test`: still readable, and unique per
 * test, because the tests run in parallel against one app and no endpoint lists the members to clean up.
 */
export function uniqueEmail(email: string): string {
  const at = email.indexOf('@');
  return `${email.slice(0, at)}-${randomUUID().slice(0, 8)}${email.slice(at)}`;
}

/**
 * Creates a member as the librarian (POST /api/members), then signs in as that member with a client that
 * sends no credentials (POST /api/auth/login). Returns the account and its bearer token. Fails loudly.
 */
export async function createMember(
  librarian: ApiClient,
  visitor: ApiClient,
  seed: MemberSeed | undefined,
): Promise<{ account: Member; token: string }> {
  if (!seed) throw new Error('This test needs a member: add it to seed.members in the spec data and test.use() it.');
  const password = requireEnv('DEMO_MEMBER_PASSWORD');
  const created = await librarian.accounts.postMember({ name: seed.name, email: uniqueEmail(seed.email), password });
  await expect(created, `create the member ${seed.name}`).toBeOK();
  const account = await created.json();
  const signedIn = await visitor.accounts.postLogin({ email: account.email, password });
  await expect(signedIn, `sign in as ${account.email}`).toBeOK();
  return { account, token: (await signedIn.json()).token };
}

/** Returns what the member still has on loan (an account with loans can't be deleted), then deletes it. Safe when it is gone. */
export async function cleanupMember(librarian: ApiClient, account: Member): Promise<void> {
  for (const loan of await listLoans(librarian, { memberId: account.id })) {
    const back = await librarian.loans.postLoanReturn(loan.id);
    expect([200, 409], `return ${loan.book.title} (409: already returned)`).toContain(back.status());
  }
  const deleted = await librarian.accounts.deleteMember(account.id);
  expect([204, 404], `delete the member ${account.email}`).toContain(deleted.status());
}
