import fixture from '../data/loans/03-renew.json' with { type: 'json' };
import { dateFromToday } from '../support/dates';
import { test, expect } from '../support/fixtures';

const { data } = fixture;

// Every test signs in as a member of its own (see support/fixtures.ts).
test.use({ memberSeeds: data.seed.members });

test.describe('Loans - Renew', () => {
  test('1 - renews a loan from My loans: due 14 days after the previous due date, no renewals left', async ({
    member,
    loansPage,
  }) => {
    const it = data.scenarios.it1;
    await member.setUpLoans(it.loans); // borrowed 5 days ago, so "after the due date" and "after today" differ
    await loansPage.goto();
    const row = loansPage.row(it.book.title);
    await expect(row.dueDate).toHaveText(dateFromToday(it.dueInDaysBefore));
    await expect(row.renewalsLeft).toHaveText(it.renewalsLeftBefore);

    expect((await loansPage.renew(it.book.title)).ok()).toBe(true);
    await expect(row.dueDate).toHaveText(dateFromToday(it.dueInDaysAfter));
    await expect(row.renewalsLeft).toHaveText(it.renewalsLeftAfter);
  });

  for (const scenario of data.scenarios.it2) {
    test(`2 - refuses to renew a loan ${scenario.case}, says why and keeps its due date and renewals left`, async ({
      member,
      loansPage,
    }) => {
      await member.setUpLoans(scenario.loans);
      await loansPage.goto();
      const row = loansPage.row(scenario.book.title);
      await expect(row.dueDate).toHaveText(dateFromToday(scenario.dueInDays));
      await expect(row.renewalsLeft).toHaveText(scenario.renewalsLeft);

      await loansPage.renew(scenario.book.title);
      await expect(loansPage.alert).toHaveText(scenario.expectedMessage);

      await loansPage.goto(); // what the app saved, not what the page still shows
      await expect(row.dueDate).toHaveText(dateFromToday(scenario.dueInDays));
      await expect(row.renewalsLeft).toHaveText(scenario.renewalsLeft);
    });
  }
});
