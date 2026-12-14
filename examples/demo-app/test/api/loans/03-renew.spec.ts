import fixture from '../data/loans/03-renew.json' with { type: 'json' };
import { dateFromToday } from '../support/dates';
import { test, expect } from '../support/fixtures';
import { expectContract } from '../support/schema';
import { setUpLoans } from '../support/setup/loans';

const { data } = fixture;

// Every test works with a member of its own (see support/fixtures.ts).
test.use({ memberSeeds: data.seed.members });

test.describe('Loans - Renew API', () => {
  for (const row of data.scenarios.it1) {
    test(`1 - renews a loan ${row.case}: due 14 days after its current due date, no renewals left`, async ({ member, seedBooks }) => {
      const books = await seedBooks(row.books);
      const [loan] = await setUpLoans(member.api, books, row.loans);
      expect(loan.dueOn, 'due date before the renewal').toBe(dateFromToday(row.dueInDaysBefore));

      const res = await member.api.loans.postLoanRenew(loan.id);
      expect(res.status()).toBe(200);
      await expectContract(res, 'renewLoan');
      const renewed = await res.json();
      expect(renewed).toMatchObject({ ...row.expected, dueOn: dateFromToday(row.expectedDueInDays) });

      const readBack = await member.api.loans.getLoan(loan.id);
      expect(readBack.status()).toBe(200);
      await expectContract(readBack, 'getLoan');
      expect(await readBack.json()).toEqual(renewed);
    });
  }

  for (const row of data.scenarios.it2) {
    test(`2 - refuses to renew a loan ${row.case} with ${row.expectedError.code}: due date and renewals left unchanged`, async ({
      member,
      seedBooks,
    }) => {
      const books = await seedBooks(row.books);
      const [loan] = await setUpLoans(member.api, books, row.loans);

      const res = await member.api.loans.postLoanRenew(loan.id);
      expect(res.status()).toBe(409);
      await expectContract(res, 'renewLoan');
      expect(await res.json()).toMatchObject({ error: row.expectedError });

      const readBack = await member.api.loans.getLoan(loan.id);
      expect(readBack.status()).toBe(200);
      await expectContract(readBack, 'getLoan');
      const after = await readBack.json();
      expect(after, 'the loan as it was before the refused renewal').toEqual(loan);
      expect(after).toMatchObject({ ...row.expected, dueOn: dateFromToday(row.expectedDueInDays) });
    });
  }
});
