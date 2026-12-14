import fixture from '../data/loans/01-borrow.json' with { type: 'json' };
import { dateFromToday } from '../support/dates';
import { test, expect } from '../support/fixtures';
import { expectContract } from '../support/schema';
import { availableCopies, bookTitled } from '../support/setup/catalog';
import { listLoans, setUpLoans } from '../support/setup/loans';

const { data } = fixture;

// Tests that request `member` or `otherMember` get members of their own (see support/fixtures.ts).
test.use({ memberSeeds: data.seed.members });

test.describe('Loans - Borrow API', () => {
  test('1 - borrows a book with a copy on the shelf: an active loan from today, due in 14 days, 0 renewals and 1 left', async ({
    member,
    seedBooks,
  }) => {
    const it = data.scenarios.it1;
    const [book] = await seedBooks(it.books);

    const res = await member.api.loans.postLoan({ bookId: book.id });
    expect(res.status()).toBe(201);
    await expectContract(res, 'postLoan');
    const loan = await res.json();
    expect(res.headers()['location']).toBe(`/api/loans/${loan.id}`);
    expect(loan).toMatchObject({
      ...it.expectedLoan,
      book: { title: book.title, author: book.author },
      memberId: member.account.id,
      borrowedOn: dateFromToday(0),
      dueOn: dateFromToday(data.scope.loanDays),
    });

    const list = await member.api.loans.getLoans();
    expect(list.status()).toBe(200);
    await expectContract(list, 'getLoans');
    expect((await list.json()).data).toEqual([loan]);
  });

  test('2 - stops a member at 3 books on loan: the third borrow succeeds, the fourth is refused with LOAN_LIMIT_REACHED and not saved', async ({
    member,
    seedBooks,
  }) => {
    const it = data.scenarios.it2;
    const books = await seedBooks(it.books);
    await setUpLoans(member.api, books, it.loans); // 2 books on loan

    const third = await member.api.loans.postLoan({ bookId: bookTitled(books, it.third).id });
    expect(third.status()).toBe(201);
    await expectContract(third, 'postLoan');
    expect(await third.json()).toMatchObject({ book: { title: it.third } });

    const fourthBook = bookTitled(books, it.fourth);
    const fourth = await member.api.loans.postLoan({ bookId: fourthBook.id });
    expect(fourth.status()).toBe(409);
    await expectContract(fourth, 'postLoan');
    expect(await fourth.json()).toMatchObject({ error: it.expectedError });

    expect((await listLoans(member.api)).map((loan) => loan.book.title)).toEqual(it.expectedTitles);
    expect(await availableCopies(member.api, fourthBook.id)).toBe(fourthBook.copies);
  });

  test('3 - frees a place under the loan limit when a book is returned: the next borrow succeeds, 3 books on loan again', async ({
    member,
    seedBooks,
  }) => {
    const it = data.scenarios.it3;
    const books = await seedBooks(it.books);
    const [first] = await setUpLoans(member.api, books, it.loans); // 3 books on loan

    const back = await member.api.loans.postLoanReturn(first.id);
    expect(back.status()).toBe(200);
    await expectContract(back, 'returnLoan');

    const next = await member.api.loans.postLoan({ bookId: bookTitled(books, it.next).id });
    expect(next.status()).toBe(201);
    await expectContract(next, 'postLoan');
    expect(await next.json()).toMatchObject({ book: { title: it.next } });

    const list = await member.api.loans.getLoans();
    expect(list.status()).toBe(200);
    await expectContract(list, 'getLoans');
    const { data: onLoan, meta } = await list.json();
    expect(onLoan.map((loan) => loan.book.title)).toEqual(it.expectedTitles);
    expect(meta.total).toBe(it.expectedTitles.length);
  });

  test('4 - refuses a second copy of a book the member has on loan with ALREADY_BORROWED: no second loan, same copies on the shelf', async ({
    member,
    seedBooks,
  }) => {
    const it = data.scenarios.it4;
    const books = await seedBooks(it.books);
    const [loan] = await setUpLoans(member.api, books, it.loans);
    const book = books[0];
    expect(await availableCopies(member.api, book.id), 'copies still on the shelf').toBe(it.expectedAvailable);

    const res = await member.api.loans.postLoan({ bookId: book.id });
    expect(res.status()).toBe(409);
    await expectContract(res, 'postLoan');
    expect(await res.json()).toMatchObject({ error: it.expectedError });

    expect(await listLoans(member.api)).toEqual([loan]);
    expect(await availableCopies(member.api, book.id)).toBe(it.expectedAvailable);
  });

  test('5 - applies the one-copy rule only to a book on loan right now: another member may borrow it, and so may the member after returning it', async ({
    member,
    otherMember,
    seedBooks,
  }) => {
    const it = data.scenarios.it5;
    const books = await seedBooks(it.books);
    const [loan] = await setUpLoans(member.api, books, it.loans);
    const book = books[0];

    await test.step('another member borrows a copy of the book the member has on loan', async () => {
      const res = await otherMember.api.loans.postLoan({ bookId: book.id });
      expect(res.status()).toBe(201);
      await expectContract(res, 'postLoan');
      expect(await res.json()).toMatchObject({ book: { title: book.title }, memberId: otherMember.account.id });
    });

    await test.step('the member returns the book, then borrows it again', async () => {
      const back = await member.api.loans.postLoanReturn(loan.id);
      expect(back.status()).toBe(200);
      await expectContract(back, 'returnLoan');
      const res = await member.api.loans.postLoan({ bookId: book.id });
      expect(res.status()).toBe(201);
      await expectContract(res, 'postLoan');
      expect(await res.json()).toMatchObject({ book: { title: book.title }, memberId: member.account.id });
    });
  });

  test('6 - refuses a borrow with NO_COPIES_AVAILABLE when another member has the only copy: no loan, still 0 on the shelf', async ({
    member,
    otherMember,
    seedBooks,
  }) => {
    const it = data.scenarios.it6;
    const books = await seedBooks(it.books);
    await setUpLoans(otherMember.api, books, it.otherMemberLoans);
    const book = books[0];

    const res = await member.api.loans.postLoan({ bookId: book.id });
    expect(res.status()).toBe(409);
    await expectContract(res, 'postLoan');
    expect(await res.json()).toMatchObject({ error: it.expectedError });

    expect(await listLoans(member.api)).toEqual([]);
    expect(await availableCopies(member.api, book.id)).toBe(it.expectedAvailable);
  });

  test('7 - refuses a borrow without credentials with 401: no loan, same copies on the shelf', async ({ api, apiAs, seedBooks }) => {
    const it = data.scenarios.it7;
    const [book] = await seedBooks(it.books);

    const res = await (await apiAs(null)).loans.postLoan({ bookId: book.id });
    expect(res.status()).toBe(401);
    await expectContract(res, 'postLoan');
    expect(await res.json()).toMatchObject({ error: it.expectedError });

    expect(await availableCopies(api, book.id)).toBe(book.copies);
    const loans = await listLoans(api, { status: 'all' }); // the librarian sees everyone's loans
    expect(loans.filter((loan) => loan.book.title === book.title)).toEqual([]);
  });

  test('8 - refuses a borrow by a librarian with MEMBERS_ONLY: no loan, same copies on the shelf', async ({ api, seedBooks }) => {
    const it = data.scenarios.it8;
    const [book] = await seedBooks(it.books);

    const res = await api.loans.postLoan({ bookId: book.id }); // `api` calls as the librarian
    expect(res.status()).toBe(403);
    await expectContract(res, 'postLoan');
    expect(await res.json()).toMatchObject({ error: it.expectedError });

    expect(await availableCopies(api, book.id)).toBe(book.copies);
    const loans = await listLoans(api, { status: 'all' });
    expect(loans.filter((loan) => loan.book.title === book.title)).toEqual([]);
  });
});
