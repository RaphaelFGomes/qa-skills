import fixture from '../data/loans/01-borrow.json' with { type: 'json' };
import { dateFromToday } from '../support/dates';
import { test, expect } from '../support/fixtures';

const { data } = fixture;

// Tests that request `member` sign in as a member of their own (see support/fixtures.ts).
test.use({ memberSeeds: data.seed.members });

test.describe('Loans - Borrow', () => {
  test('1 - borrows a book from the catalog: due in 14 days with 1 renewal left, one copy fewer on the shelf', async ({
    librarian,
    member,
    catalogPage,
    loansPage,
  }) => {
    const it = data.scenarios.it1;
    await librarian.returnLoansOf([it.book.id]);
    await catalogPage.goto({ q: it.book.title });
    const card = catalogPage.card(it.book.title);
    await expect(card.availability).toHaveText(it.availableBefore);

    expect((await catalogPage.borrow(it.book.title)).ok()).toBe(true);
    await expect(card.availability).toHaveText(it.availableAfter);

    await loansPage.goto();
    const row = loansPage.row(it.book.title);
    await expect(row.dueDate).toHaveText(dateFromToday(data.scope.loanDays));
    await expect(row.renewalsLeft).toHaveText(it.renewalsLeft);
  });

  test("2 - borrows a book from its page: one copy fewer on the page, due in 14 days", async ({
    librarian,
    member,
    bookPage,
    loansPage,
  }) => {
    const it = data.scenarios.it2;
    await librarian.returnLoansOf([it.book.id]);
    await bookPage.goto(it.book.id);
    await expect(bookPage.availability).toHaveText(it.availableBefore);

    expect((await bookPage.borrow()).ok()).toBe(true);
    await expect(bookPage.availability).toHaveText(it.availableAfter);

    await loansPage.goto();
    await expect(loansPage.row(it.book.title).dueDate).toHaveText(dateFromToday(data.scope.loanDays));
  });

  for (const scenario of data.scenarios.it3) {
    test(`3 - refuses a borrow when ${scenario.case}, says why and adds no loan`, async ({
      librarian,
      member,
      otherMember,
      catalogPage,
      loansPage,
    }) => {
      await librarian.returnLoansOf([scenario.book.id]);
      await member.setUpLoans(scenario.loans);
      await catalogPage.goto({ q: scenario.book.title });
      // Borrow is disabled when no copy is on the shelf, so the last copy goes after the page loaded.
      await otherMember.setUpLoans(scenario.takenByOtherMember);

      await catalogPage.borrow(scenario.book.title);
      await expect(catalogPage.alert).toHaveText(scenario.expectedMessage);

      await loansPage.goto();
      await expect(loansPage.titles).toHaveText(scenario.expectedLoans);
    });
  }

  test.describe('as a librarian', () => {
    test.use({ storageState: 'playwright/.auth/librarian.json' });

    test(
      "4 - shows a librarian no Borrow button on the catalog or a book's page, and creates no loan",
      { tag: '@costly' },
      async ({ librarian, catalogPage, bookPage }) => {
        const it = data.scenarios.it4;
        await librarian.returnLoansOf([it.book.id]);
        await catalogPage.goto({ q: it.book.title });
        const card = catalogPage.card(it.book.title);
        await expect(card.availability).toHaveText(it.available);
        await expect(card.borrowButton).toHaveCount(0);

        await bookPage.goto(it.book.id);
        await expect(bookPage.availability).toHaveText(it.available);
        await expect(bookPage.borrowButton).toHaveCount(0);

        const me = await librarian.accounts.getMe();
        expect(await librarian.loans.getLoans({ memberId: me.id, status: 'all' })).toEqual([]);
      },
    );
  });
});
