import fixture from '../data/loans/05-fines-block.json' with { type: 'json' };
import type { ApiClient } from '../support/api/client';
import type { Fines } from '../support/api/types';
import { dateFromToday } from '../support/dates';
import { test, expect } from '../support/fixtures';
import { expectContract } from '../support/schema';
import { availableCopies, bookTitled } from '../support/setup/catalog';
import { listLoans, setUpLoans } from '../support/setup/loans';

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

test.describe('Loans - Fines block API', () => {
  test('1 - lifts the block as soon as a member pays 5.00: paid 5.00, nothing owed, not blocked, and the next borrow succeeds', async ({
    member,
    seedBooks,
  }) => {
    const it = data.scenarios.it1;
    const books = await seedBooks(it.books);
    await setUpLoans(member.api, books, it.loans); // returned 10 days late: a fine of 5.00
    await expectFines(member.api, it.owed);

    const res = await member.api.fines.postMyFinesPay();
    expect(res.status()).toBe(200);
    await expectContract(res, 'payMyFines');
    expect(await res.json()).toEqual(it.expectedPayment);

    await expectFines(member.api, it.afterPaying);
    const next = await member.api.loans.postLoan({ bookId: bookTitled(books, it.next).id });
    expect(next.status()).toBe(201);
    await expectContract(next, 'postLoan');
    expect(await next.json()).toMatchObject({ book: { title: it.next } });
  });

  for (const row of data.scenarios.it2) {
    test(`2 - refuses a borrow with FINES_UNPAID to a member who owes ${row.case}, says how much, and saves no loan`, async ({
      member,
      seedBooks,
    }) => {
      const books = await seedBooks(row.books);
      await setUpLoans(member.api, books, row.loans); // a late return that leaves the amount owed
      await expectFines(member.api, row.owed);
      const wanted = bookTitled(books, row.wanted);

      const res = await member.api.loans.postLoan({ bookId: wanted.id });
      expect(res.status()).toBe(403);
      await expectContract(res, 'postLoan');
      expect(await res.json()).toMatchObject({ error: row.expectedError });

      expect(await listLoans(member.api)).toEqual([]);
      expect(await availableCopies(member.api, wanted.id)).toBe(wanted.copies);
    });
  }

  test('3 - refuses a renewal with FINES_UNPAID to a member who owes 5.00: due date and renewals left unchanged', async ({
    member,
    seedBooks,
  }) => {
    const it = data.scenarios.it3;
    const books = await seedBooks(it.books);
    const [onLoan] = await setUpLoans(member.api, books, it.loans); // a loan, then a late return that owes 5.00
    await expectFines(member.api, it.owed);

    const res = await member.api.loans.postLoanRenew(onLoan.id);
    expect(res.status()).toBe(403);
    await expectContract(res, 'renewLoan');
    expect(await res.json()).toMatchObject({ error: it.expectedError });

    const readBack = await member.api.loans.getLoan(onLoan.id);
    expect(readBack.status()).toBe(200);
    await expectContract(readBack, 'getLoan');
    const after = await readBack.json();
    expect(after, 'the loan as it was before the refused renewal').toEqual(onLoan);
    expect(after).toMatchObject({ ...it.expectedLoan, dueOn: dateFromToday(it.expectedDueInDays) });
  });

  test('4 - still lets a member who owes 4.50 borrow and renew', async ({ member, seedBooks }) => {
    const it = data.scenarios.it4;
    const books = await seedBooks(it.books);
    const [onLoan] = await setUpLoans(member.api, books, it.loans); // a loan, then a late return that owes 4.50
    await expectFines(member.api, it.owed);

    await test.step('borrows another book', async () => {
      const res = await member.api.loans.postLoan({ bookId: bookTitled(books, it.next).id });
      expect(res.status()).toBe(201);
      await expectContract(res, 'postLoan');
      expect(await res.json()).toMatchObject({ book: { title: it.next } });
    });

    await test.step('renews the loan it already had', async () => {
      const res = await member.api.loans.postLoanRenew(onLoan.id);
      expect(res.status()).toBe(200);
      await expectContract(res, 'renewLoan');
      expect(await res.json()).toMatchObject({ ...it.expectedRenewal, dueOn: dateFromToday(it.expectedDueInDays) });
    });
  });

  test('5 - adds up the fines of two returns 5 days late each to 5.00, which blocks the next borrow', async ({ member, seedBooks }) => {
    const it = data.scenarios.it5;
    const books = await seedBooks(it.books);
    const loans = await setUpLoans(member.api, books, it.loans); // two loans 5 days late

    for (const [i, loan] of loans.entries()) {
      const res = await member.api.loans.postLoanReturn(loan.id);
      expect(res.status()).toBe(200);
      await expectContract(res, 'returnLoan');
      expect(await res.json()).toMatchObject({ fine: it.finePerReturn });
      await expectFines(member.api, it.afterEachReturn[i]);
    }

    const refused = await member.api.loans.postLoan({ bookId: bookTitled(books, it.wanted).id });
    expect(refused.status()).toBe(403);
    await expectContract(refused, 'postLoan');
    expect(await refused.json()).toMatchObject({ error: it.expectedError });
  });

  test('6 - still lets a member who owes 5.00 return a book: its copy goes back on the shelf', async ({ member, seedBooks }) => {
    const it = data.scenarios.it6;
    const books = await seedBooks(it.books);
    const [onLoan] = await setUpLoans(member.api, books, it.loans); // a loan, then a late return that owes 5.00
    await expectFines(member.api, it.owed);
    const book = bookTitled(books, it.returnBook);
    expect(await availableCopies(member.api, book.id), 'copies on the shelf while on loan').toBe(it.availableOnLoan);

    const res = await member.api.loans.postLoanReturn(onLoan.id);
    expect(res.status()).toBe(200);
    await expectContract(res, 'returnLoan');
    expect(await res.json()).toMatchObject({ ...it.expectedLoan, returnedOn: dateFromToday(0) });

    expect(await availableCopies(member.api, book.id)).toBe(it.availableAfterReturn);
  });
});
