import fixture from '../data/accessibility/02-wcag-scan.json' with { type: 'json' };
import { axeViolations } from '../support/accessibility';
import { test, expect } from '../support/fixtures';

const { data } = fixture;

// Tests that request `member` sign in as a member of their own (see support/fixtures.ts).
test.use({ memberSeeds: data.seed.members });

test.describe('Accessibility - WCAG 2.2 AA scan', () => {
  for (const scenario of data.scenarios.it1) {
    test(`1 - finds no WCAG 2.2 A or AA violations on ${scenario.case}`, async ({ member, page }) => {
      await member.setUpLoans(scenario.loans);
      await page.goto(scenario.path);
      expect(await axeViolations(page, data.scope.tags)).toEqual([]);
    });
  }

  for (const scenario of data.scenarios.it2) {
    test(`2 - finds no WCAG 2.2 A or AA violations on ${scenario.case} with a refusal message on screen`, async ({
      member,
      page,
      libraryPage,
    }) => {
      await member.setUpLoans(scenario.loans);
      await page.goto(scenario.path);
      await page.getByRole('button', { name: scenario.button, exact: true }).click();
      await expect(libraryPage.alert).toHaveText(scenario.expectedMessage);
      expect(await axeViolations(page, data.scope.tags)).toEqual([]);
    });
  }

  test.describe('signed out', () => {
    test.use({ storageState: { cookies: [], origins: [] } });

    test('3 - finds no WCAG 2.2 A or AA violations on the sign-in page', async ({ page }) => {
      await page.goto(data.scenarios.it3.path);
      expect(await axeViolations(page, data.scope.tags)).toEqual([]);
    });
  });
});
