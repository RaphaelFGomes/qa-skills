import fixture from '../data/loans/04-return-and-fines.json' with { type: 'json' };
import type { ApiClient } from '../support/api/client';
import type { Fines } from '../support/api/types';
import { dateFromToday } from '../support/dates';
import { test, expect } from '../support/fixtures';
import { expectContract } from '../support/schema';
import { availableCopies } from '../support/setup/catalog';
import { setUpLoans } from '../support/setup/loans';

const { data } = fixture;

// Every test works with a member of its own (see support/fixtures.ts).
test.use({ memberSeeds: data.seed.members });

/** Asserts the member's unpaid fines (GET /api/members/me/fines): status, contract and values. */
async function expectFines(api: ApiClient, expected: Partial<Fines>): Promise<void> {
  const res = await api.fines.getMyFines();
  expect(res.status()).toBe(200);
  await expectContract(res, 'getMyFines');
  expect(await res.json()).toMatchObject(expected);
}

test.describe('Loans - Return and fines API', () => {
  test('1 - returns a loan before its due date and one on its due date without a fine: returned today, fine 0, nothing owed', async ({
    member,
    seedBooks,
  }) => {
    const it = data.scenarios.it1;
    const books = await seedBooks(it.books);
    const loans = await setUpLoans(member.api, books, it.loans); // one due in 14 days, one due today

    for (const [i, loan] of loans.entries()) {
      expect(loan.dueOn, `${loan.book.title} is due on`).toBe(dateFromToday(it.dueInDays[i]));
      const res = await member.api.loans.postLoanReturn(loan.id);
      expect(res.status()).toBe(200);
      await expectContract(res, 'returnLoan');
      expect(await res.json()).toMatchObject({ ...it.expectedLoan, returnedOn: dateFromToday(0) });
    }

    await expectFines(member.api, it.expectedFines);
  });

  for (const row of data.scenarios.it2) {
    test(`2 - adds a fine of 0.50 for each day late: ${row.case}, added to what the member owes`, async ({ member, seedBooks }) => {
      const books = await seedBooks(row.books);
      const [loan] = await setUpLoans(member.api, books, row.loans);
      expect(loan.overdueDays, 'days late before the return').toBe(row.daysLate);

      const res = await member.api.loans.postLoanReturn(loan.id);
      expect(res.status()).toBe(200);
      await expectContract(res, 'returnLoan');
      expect(await res.json()).toMatchObject({ ...row.expectedLoan, returnedOn: dateFromToday(0) });

      await expectFines(member.api, row.expectedFines);
    });
  }

  for (const row of data.scenarios.it3) {
    test(`3 - caps the fine at 10.00 a loan: ${row.case}`, async ({ member, seedBooks }) => {
      const books = await seedBooks(row.books);
      const [loan] = await setUpLoans(member.api, books, row.loans);
      expect(loan.overdueDays, 'days late before the return').toBe(row.daysLate);

      const res = await member.api.loans.postLoanReturn(loan.id);
      expect(res.status()).toBe(200);
      await expectContract(res, 'returnLoan');
      expect(await res.json()).toMatchObject(row.expectedLoan);
    });
  }

  test("4 - counts a renewed loan's days late from its renewed due date: 2 days late is a fine of 1.00, not 8.00", async ({
    member,
    seedBooks,
  }) => {
    const it = data.scenarios.it4;
    const books = await seedBooks(it.books);
    const [loan] = await setUpLoans(member.api, books, it.loans); // renewed, then moved 30 days into the past
    expect(loan).toMatchObject({ ...it.before, dueOn: dateFromToday(it.dueInDaysBefore) });

    const res = await member.api.loans.postLoanReturn(loan.id);
    expect(res.status()).toBe(200);
    await expectContract(res, 'returnLoan');
    expect(await res.json()).toMatchObject(it.expectedLoan);
  });

  test('5 - refuses to return a loan twice with LOAN_NOT_ACTIVE: one copy back on the shelf, one fine', async ({ member, seedBooks }) => {
    const it = data.scenarios.it5;
    const books = await seedBooks(it.books);
    const [loan] = await setUpLoans(member.api, books, it.loans); // 3 days late
    const book = books[0];
    expect(await availableCopies(member.api, book.id), 'copies on the shelf while on loan').toBe(it.availableOnLoan);

    const first = await member.api.loans.postLoanReturn(loan.id);
    expect(first.status()).toBe(200);
    await expectContract(first, 'returnLoan');
    const returned = await first.json();
    expect(returned).toMatchObject(it.expectedLoan);

    const second = await member.api.loans.postLoanReturn(loan.id);
    expect(second.status()).toBe(409);
    await expectContract(second, 'returnLoan');
    expect(await second.json()).toMatchObject({ error: it.expectedError });

    expect(await availableCopies(member.api, book.id)).toBe(it.availableAfterReturn);
    await expectFines(member.api, it.expectedFines);
    const readBack = await member.api.loans.getLoan(loan.id);
    expect(readBack.status()).toBe(200);
    await expectContract(readBack, 'getLoan');
    expect(await readBack.json()).toEqual(returned);
  });
});
