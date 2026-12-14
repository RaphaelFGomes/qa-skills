import fixture from '../data/loans/02-availability.json' with { type: 'json' };
import { test, expect } from '../support/fixtures';

const { data } = fixture;

// Tests that request `member` sign in as a member of their own (see support/fixtures.ts).
test.use({ memberSeeds: data.seed.members });

test.describe('Loans - Availability', () => {
  test('1 - shows for every book on the catalog how many copies are on the shelf out of the total', async ({
    librarian,
    catalogPage,
  }) => {
    const it = data.scenarios.it1;
    await librarian.returnLoansOf([it.book.id]);
    await catalogPage.goto();
    await expect(catalogPage.cards).toHaveCount(it.booksOnFirstPage);
    const pattern = new RegExp(it.pattern);
    await expect(catalogPage.availability).toHaveText(Array.from({ length: it.booksOnFirstPage }, () => pattern));
    await expect(catalogPage.card(it.book.title).availability).toHaveText(it.available);
  });

  test("2 - shows one copy fewer after a borrow and every copy again after the return, on the catalog and the book's page", async ({
    librarian,
    member,
    catalogPage,
    bookPage,
  }) => {
    const it = data.scenarios.it2;
    await librarian.returnLoansOf([it.book.id]);
    await catalogPage.goto({ q: it.book.title });
    await expect(catalogPage.card(it.book.title).availability).toHaveText(it.availableBefore);

    const [loan] = await member.setUpLoans(it.loans);
    await test.step('after a member borrows one copy', async () => {
      await catalogPage.goto({ q: it.book.title });
      await expect(catalogPage.card(it.book.title).availability).toHaveText(it.availableOnLoan);
      await bookPage.goto(it.book.id);
      await expect(bookPage.availability).toHaveText(it.availableOnLoan);
    });

    await member.loans.postLoanReturn(loan.id);
    await test.step('after that copy is returned', async () => {
      await catalogPage.goto({ q: it.book.title });
      await expect(catalogPage.card(it.book.title).availability).toHaveText(it.availableAfterReturn);
      await bookPage.goto(it.book.id);
      await expect(bookPage.availability).toHaveText(it.availableAfterReturn);
    });
  });
});
