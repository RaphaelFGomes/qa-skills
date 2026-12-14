import fixture from '../data/loans/02-availability.json' with { type: 'json' };
import type { ApiClient } from '../support/api/client';
import type { Book } from '../support/api/types';
import { test, expect } from '../support/fixtures';
import { expectContract } from '../support/schema';
import { availableCopies, bookTitled } from '../support/setup/catalog';
import { listLoans } from '../support/setup/loans';

const { data } = fixture;

// Tests that request `member` or `otherMember` get members of their own (see support/fixtures.ts).
test.use({ memberSeeds: data.seed.members });

/** Asserts the book's copies on the shelf, both in GET /api/books/{id} and in the catalog search for its title. */
async function expectOnShelf(api: ApiClient, book: Book, available: number): Promise<void> {
  const one = await api.books.getBook(book.id);
  expect(one.status()).toBe(200);
  await expectContract(one, 'getBook');
  expect(await one.json()).toMatchObject({ title: book.title, copies: book.copies, available });

  const search = await api.books.getBooks({ q: book.title });
  expect(search.status()).toBe(200);
  await expectContract(search, 'getBooks');
  expect((await search.json()).data).toEqual([expect.objectContaining({ title: book.title, available })]);
}

/**
 * The titles GET /api/books returns with the `available` filter, in the order received, after checking the
 * status, the contract, and that every row has a copy on the shelf (true) or none (false).
 */
async function titlesWhereAvailable(api: ApiClient, query: Record<string, string>, available: boolean): Promise<string[]> {
  const res = await api.books.getBooks({ ...query, available: String(available) });
  expect(res.status()).toBe(200);
  await expectContract(res, 'getBooks');
  const books = (await res.json()).data;
  for (const book of books) expect(book.available > 0, `${book.title}: ${book.available} on the shelf`).toBe(available);
  return books.map((book) => book.title);
}

test.describe('Loans - Availability API', () => {
  test('1 - takes a copy off the shelf on a borrow and puts it back on the return, in the book and in the catalog search alike', async ({
    member,
    seedBooks,
  }) => {
    const it = data.scenarios.it1;
    const [book] = await seedBooks(it.books);
    await test.step('before the borrow', () => expectOnShelf(member.api, book, it.expectedAvailable.before));

    const borrowed = await member.api.loans.postLoan({ bookId: book.id });
    expect(borrowed.status()).toBe(201);
    await test.step('after the borrow', () => expectOnShelf(member.api, book, it.expectedAvailable.onLoan));

    const returned = await member.api.loans.postLoanReturn((await borrowed.json()).id);
    expect(returned.status()).toBe(200);
    await test.step('after the return', () => expectOnShelf(member.api, book, it.expectedAvailable.afterReturn));
  });

  test('2 - gives the last copy to only one of two members borrowing it at the same time: one 201, one NO_COPIES_AVAILABLE, 0 on the shelf', async ({
    api,
    member,
    otherMember,
    seedBooks,
  }) => {
    const it = data.scenarios.it2;
    const [book] = await seedBooks(it.books);

    const responses = await Promise.all([
      member.api.loans.postLoan({ bookId: book.id }),
      otherMember.api.loans.postLoan({ bookId: book.id }),
    ]);
    for (const res of responses) await expectContract(res, 'postLoan');
    const won = responses.filter((res) => res.status() === 201);
    const lost = responses.filter((res) => res.status() === 409);
    expect(won, 'one borrow succeeds').toHaveLength(1);
    expect(lost, 'the other one is refused').toHaveLength(1);
    expect(await lost[0].json()).toMatchObject({ error: it.expectedError });
    const loan = await won[0].json();

    expect(await availableCopies(api, book.id)).toBe(it.expectedAvailable);
    const active = await listLoans(api); // the librarian sees everyone's active loans
    expect(active.filter((candidate) => candidate.book.title === book.title)).toEqual([loan]);
  });

  test('3 - drops a book from available=true and lists it in available=false while its only copy is on loan, then lists it as available again', async ({
    member,
    seedBooks,
  }) => {
    const it = data.scenarios.it3;
    const books = await seedBooks(it.books); // the last copy, and a book that keeps copies on the shelf

    const borrowed = await member.api.loans.postLoan({ bookId: bookTitled(books, it.lastCopy).id });
    expect(borrowed.status()).toBe(201);
    await test.step('while its only copy is on loan', async () => {
      expect(await titlesWhereAvailable(member.api, it.query, true)).toEqual(it.whileOnLoan.available);
      expect(await titlesWhereAvailable(member.api, it.query, false)).toEqual(it.whileOnLoan.unavailable);
    });

    const returned = await member.api.loans.postLoanReturn((await borrowed.json()).id);
    expect(returned.status()).toBe(200);
    await test.step('after the return', async () => {
      expect(await titlesWhereAvailable(member.api, it.query, true)).toEqual(it.afterReturn.available);
    });
  });
});
