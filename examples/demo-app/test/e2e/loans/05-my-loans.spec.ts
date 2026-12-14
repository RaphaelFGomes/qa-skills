import fixture from '../data/loans/05-my-loans.json' with { type: 'json' };
import { dateFromToday } from '../support/dates';
import { test, expect } from '../support/fixtures';

const { data } = fixture;

// Every test signs in as a member of its own (see support/fixtures.ts).
test.use({ memberSeeds: data.seed.members });

test.describe('Loans - My loans', () => {
  test('1 - lists the books on loan earliest due date first, with each due date and the renewals left', async ({
    member,
    loansPage,
  }) => {
    const it = data.scenarios.it1;
    await member.setUpLoans(it.loans); // borrowed in a different order from their due dates
    await loansPage.goto();
    await expect(loansPage.titles).toHaveText(it.expectedTitles);
    await expect(loansPage.dueDates).toHaveText(it.expectedDueInDays.map((days) => dateFromToday(days)));
    await expect(loansPage.renewalsLeft).toHaveText(it.expectedRenewalsLeft);
  });

  test('2 - marks a loan 3 days past its due date as overdue by 3 days, and a loan due today as on time', async ({
    member,
    loansPage,
  }) => {
    const it = data.scenarios.it2;
    await member.setUpLoans(it.loans);
    await loansPage.goto();

    const late = loansPage.row(it.overdue.title);
    await expect(late.dueDate).toHaveText(dateFromToday(it.overdue.dueInDays));
    await expect(late.overdueBadge).toHaveText(it.overdue.status);

    const dueToday = loansPage.row(it.dueToday.title);
    await expect(dueToday.dueDate).toHaveText(dateFromToday(it.dueToday.dueInDays));
    await expect(dueToday.overdueBadge).toHaveCount(0);
    await expect(dueToday.onTimeBadge).toHaveText(it.dueToday.status);
  });
});
