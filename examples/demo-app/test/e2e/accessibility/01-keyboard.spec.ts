import fixture from '../data/accessibility/01-keyboard.json' with { type: 'json' };
import { dateFromToday } from '../support/dates';
import { test, expect } from '../support/fixtures';
import { tabTo } from '../support/keyboard';

const { data } = fixture;

// Every test signs in as a member of its own (see support/fixtures.ts).
test.use({ memberSeeds: data.seed.members });

test.describe('Accessibility - Keyboard', () => {
  for (const scenario of data.scenarios.it1) {
    test(`1 - reaches every link and button on ${scenario.case} with Tab and Shift+Tab, without trapping focus`, async ({
      member,
      page,
      libraryPage,
    }) => {
      await member.setUpLoans(scenario.loans);
      await page.goto(scenario.path);
      const count = await libraryPage.controls.count();
      expect(count).toBeGreaterThan(0);

      await test.step('Tab moves through every control in order', async () => {
        for (let index = 0; index < count; index += 1) {
          await page.keyboard.press('Tab');
          await expect(libraryPage.controls.nth(index)).toBeFocused();
        }
      });

      await test.step('Shift+Tab moves back through every control', async () => {
        for (let index = count - 2; index >= 0; index -= 1) {
          await page.keyboard.press('Shift+Tab');
          await expect(libraryPage.controls.nth(index)).toBeFocused();
        }
      });
    });
  }

  test('2 - borrows, renews, returns and pays fines with Enter or Space, without a mouse', async ({
    librarian,
    member,
    page,
    catalogPage,
    loansPage,
  }) => {
    const it = data.scenarios.it2;
    await librarian.returnLoansOf([it.borrow.book.id]);
    await member.setUpLoans(it.loans); // a loan 1 day late, to return with a fine

    await test.step(`borrow with ${it.borrow.key}`, async () => {
      await catalogPage.goto({ q: it.borrow.book.title });
      const card = catalogPage.card(it.borrow.book.title);
      await expect(card.availability).toHaveText(it.borrow.availableBefore);
      await tabTo(page, card.borrowButton);
      await page.keyboard.press(it.borrow.key);
      await expect(card.availability).toHaveText(it.borrow.availableAfter);
    });

    await test.step(`renew with ${it.renew.key}`, async () => {
      await loansPage.goto();
      const row = loansPage.row(it.borrow.book.title);
      await expect(row.dueDate).toHaveText(dateFromToday(it.borrow.dueInDays));
      await tabTo(page, row.renewButton);
      await page.keyboard.press(it.renew.key);
      await expect(row.dueDate).toHaveText(dateFromToday(it.renew.dueInDays));
      await expect(row.renewalsLeft).toHaveText(it.renew.renewalsLeft);
    });

    await test.step(`return with ${it.return.key}`, async () => {
      const row = loansPage.row(it.return.book.title);
      await tabTo(page, row.returnButton);
      await page.keyboard.press(it.return.key);
      await expect(loansPage.finesTotal).toHaveText(it.return.owed);
      await expect(row.root).toHaveCount(0);
    });

    await test.step(`pay fines with ${it.payFines.key}`, async () => {
      await tabTo(page, loansPage.payFinesButton);
      await page.keyboard.press(it.payFines.key);
      await expect(loansPage.finesTotal).toHaveText(it.payFines.owed);
    });
  });
});
