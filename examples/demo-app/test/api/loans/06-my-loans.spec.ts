import fixture from '../data/loans/06-my-loans.json' with { type: 'json' };
import { dateFromToday } from '../support/dates';
import { test, expect } from '../support/fixtures';
import { expectContract } from '../support/schema';
import { setUpLoans } from '../support/setup/loans';

const { data } = fixture;

// Tests that request `member` or `otherMember` get members of their own (see support/fixtures.ts).
test.use({ memberSeeds: data.seed.members });

test.describe('Loans - My loans API', () => {
  test("1 - lists only the member's own books on loan, earliest due date first, without the returned loan", async ({
    member,
    otherMember,
    seedBooks,
  }) => {
    const it = data.scenarios.it1;
    const books = await seedBooks(it.books);
    await setUpLoans(member.api, books, it.loans); // one returned, then three borrowed in the opposite order of their due dates
    await setUpLoans(otherMember.api, books, it.otherMemberLoans);

    const res = await member.api.loans.getLoans();
    expect(res.status()).toBe(200);
    await expectContract(res, 'getLoans');
    const { data: loans, meta } = await res.json();
    expect(loans.map((loan) => loan.book.title)).toEqual(it.expectedTitles);
    expect(loans.map((loan) => loan.dueOn)).toEqual(it.expectedDueInDays.map((days) => dateFromToday(days)));
    for (const loan of loans) expect(loan).toMatchObject({ ...it.expectedEach, memberId: member.account.id });
    expect(meta.total).toBe(it.expectedTitles.length);
  });

  for (const row of data.scenarios.it2) {
    test(`2 - reports whether a loan ${row.case} is overdue, and by how many days`, async ({ member, seedBooks }) => {
      const books = await seedBooks(row.books);
      const [loan] = await setUpLoans(member.api, books, row.loans);

      const res = await member.api.loans.getLoan(loan.id);
      expect(res.status()).toBe(200);
      await expectContract(res, 'getLoan');
      expect(await res.json()).toMatchObject({ ...row.expected, dueOn: dateFromToday(row.dueInDays) });
    });
  }
});
