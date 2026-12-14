import fixture from '../data/loans/04-return-and-fines.json' with { type: 'json' };
import { dateFromToday } from '../support/dates';
import { test, expect } from '../support/fixtures';

const { data } = fixture;

// Every test signs in as a member of its own (see support/fixtures.ts).
test.use({ memberSeeds: data.seed.members });

test.describe('Loans - Return and fines', () => {
  test('1 - returns a book from My loans: it leaves the list and its copy goes back on the shelf', async ({
    librarian,
    member,
    bookPage,
    loansPage,
  }) => {
    const it = data.scenarios.it1;
    await librarian.returnLoansOf([it.book.id]);
    await member.setUpLoans(it.loans);
    await bookPage.goto(it.book.id);
    await expect(bookPage.availability).toHaveText(it.availableOnLoan);

    await loansPage.goto();
    expect((await loansPage.returnBook(it.book.title)).ok()).toBe(true);
    await expect(loansPage.emptyMessage).toBeVisible(); // it was the member's only loan
    await expect(loansPage.row(it.book.title).root).toHaveCount(0);

    await bookPage.goto(it.book.id);
    await expect(bookPage.availability).toHaveText(it.availableAfterReturn);
  });

  test('2 - lets a member who owes 5.00 borrow again right after paying the fines', async ({
    librarian,
    member,
    catalogPage,
    loansPage,
  }) => {
    const it = data.scenarios.it2;
    await librarian.returnLoansOf([it.book.id]);
    await member.setUpLoans(it.loans); // returned 10 days late: a fine of 5.00

    await test.step('owing 5.00, borrowing is refused', async () => {
      await catalogPage.goto({ q: it.book.title });
      await catalogPage.borrow(it.book.title);
      await expect(catalogPage.alert).toHaveText(it.expectedMessage);
    });

    await test.step('Pay fines clears what the member owes', async () => {
      await loansPage.goto();
      await expect(loansPage.finesTotal).toHaveText(it.owed);
      expect((await loansPage.payFines()).ok()).toBe(true);
      await expect(loansPage.finesTotal).toHaveText(it.owedAfterPaying);
    });

    await test.step('borrowing right after succeeds', async () => {
      await catalogPage.goto({ q: it.book.title });
      const card = catalogPage.card(it.book.title);
      await expect(card.availability).toHaveText(it.availableBefore);
      expect((await catalogPage.borrow(it.book.title)).ok()).toBe(true);
      await expect(card.availability).toHaveText(it.availableAfter);
      await loansPage.goto();
      await expect(loansPage.row(it.book.title).dueDate).toHaveText(dateFromToday(it.dueInDays));
    });
  });
});
