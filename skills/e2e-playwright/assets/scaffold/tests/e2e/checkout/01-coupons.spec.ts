import fixture from '../data/checkout/01-coupons.json' with { type: 'json' };
import { test, expect } from '../support/fixtures';

const { data } = fixture;

// Every test gets its own cart and its own copies of the seed coupons (see support/data-fixtures.ts).
test.use({ seed: data.seed });

test.describe('Checkout - Coupons', () => {
  test.beforeEach(async ({ cart, cartPage }) => {
    await cartPage.goto(cart.id);
  });

  test('1 - applies a valid coupon and shows the discounted total', async ({ coupons, cartPage }) => {
    const it = data.scenarios.it1;
    const answer = await cartPage.couponForm.apply(coupons.code(it.coupon));
    expect(answer.ok()).toBe(true);
    await expect(cartPage.total).toHaveText(it.expectedTotal);
  });

  for (const row of data.scenarios.it2) {
    test(`2 - rejects ${row.case} and keeps the original total`, async ({ coupons, cartPage }) => {
      await cartPage.couponForm.apply(coupons.code(row.coupon));
      await expect(cartPage.couponForm.error).toHaveText(row.expectedError);
      await expect(cartPage.total).toHaveText(data.scope.originalTotal);
    });
  }
});
